//! Optional read-only design references for the full MCP catalog.
//! Set OPENPENCIL_DESIGN_SUITE=1 before launch. Discovery, ToolSearch and
//! dispatch share one immutable inventory. No caller-supplied file paths.
use std::collections::BTreeMap;
use std::sync::LazyLock;

use serde_json::{json, Value};

use crate::{McpTool, ToolErrorCode, ToolOutcome};

mod designs;
#[cfg(test)]
mod tests;

type Args = BTreeMap<String, String>;

#[derive(Clone, Copy)]
enum Kind {
    Search,
    Guide,
    Get,
}

const ALL: &[Kind] = &[Kind::Search, Kind::Guide, Kind::Get];

impl Kind {
    fn name(self) -> &'static str {
        match self {
            Self::Search => "search_designs",
            Self::Guide => "design_guide",
            Self::Get => "get_design",
        }
    }

    fn descriptor(self) -> DesignTool {
        let category = json!({"type":"string","enum":designs::categories()});
        let text = json!({"type":"string","minLength":1,"maxLength":180});
        let (description, properties, required): (_, _, &[&str]) = match self {
            Self::Search => (
                "List public designs by category or all whitespace-separated search terms. Pass an exact result id to get_design.",
                json!({"query":text,"category":category}),
                &[],
            ),
            Self::Guide => (
                "Read layout, typography, palette and review guidance for a category or design id.",
                json!({"category":category}),
                &["category"],
            ),
            Self::Get => (
                "Read a reusable pattern by exact id from search_designs.",
                json!({"id":text}),
                &["id"],
            ),
        };
        let schema = json!({
            "name":self.name(), "description":description, "annotations":{"readOnlyHint":true},
            "inputSchema":{"type":"object","properties":properties,"required":required,"additionalProperties":false}
        }).to_string();
        DesignTool {
            kind: self,
            schema,
            properties,
            required,
        }
    }
}

/// An enabled entry. Construction stays private so callers cannot register
/// individual handlers outside the process-wide opt-in.
pub struct DesignTool {
    kind: Kind,
    schema: String,
    properties: Value,
    required: &'static [&'static str],
}

fn inventory(setting: Option<&str>) -> &'static [DesignTool] {
    static TOOLS: LazyLock<Vec<DesignTool>> =
        LazyLock::new(|| ALL.iter().map(|kind| kind.descriptor()).collect());
    if setting == Some("1") {
        &TOOLS
    } else {
        &[]
    }
}

pub fn enabled() -> &'static [DesignTool] {
    static ENABLED: LazyLock<&[DesignTool]> =
        LazyLock::new(|| inventory(std::env::var("OPENPENCIL_DESIGN_SUITE").ok().as_deref()));
    *ENABLED
}

// Check types before the flat MCP argument map loses the original JSON
// token. In particular, reject filePath before host file routing, including
// when an unknown tool is called with discovery switched off.
pub(crate) fn wire_arg_allowed(tool: &str, key: &str, first: u8) -> bool {
    if !ALL.iter().any(|kind| kind.name() == tool) {
        return true;
    }
    key != "filePath" && first == b'"'
}

impl DesignTool {
    pub fn name(&self) -> &'static str {
        self.kind.name()
    }

    pub fn schema(&self) -> &str {
        &self.schema
    }

    fn validate(&self, args: &Args) -> Result<(), String> {
        for name in self.required {
            if !args.contains_key(*name) {
                return Err(format!("Missing {name}"));
            }
        }
        for (key, value) in args {
            let field = self.properties.get(key).ok_or("Unknown argument")?;
            if value.trim().is_empty() || value.chars().count() > 180 {
                return Err(format!("Expected 1 to 180 characters for {key}"));
            }
            if let Some(choices) = field["enum"].as_array() {
                if !choices.iter().any(|s| s == value) {
                    return Err(format!("Unknown {key}"));
                }
            }
        }
        Ok(())
    }

    fn execute(&self, args: &Args) -> Result<Value, String> {
        self.validate(args)?;
        match self.kind {
            Kind::Search => Ok(designs::search(args)),
            Kind::Guide => Ok(designs::guide(&args["category"])),
            Kind::Get => designs::get(&args["id"]),
        }
    }
}

impl McpTool for &DesignTool {
    fn name(&self) -> &str {
        DesignTool::name(self)
    }

    fn call(&self, args: &Args) -> ToolOutcome {
        match self.execute(args) {
            Ok(value) => ToolOutcome::OkJson(value.to_string()),
            Err(message) => ToolOutcome::Err(ToolErrorCode::InvalidArgument, message),
        }
    }
}
