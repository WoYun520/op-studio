use super::*;
use crate::{parse_tool_call, ToolRegistry, ToolResponse};

fn registry(setting: Option<&str>) -> ToolRegistry {
    let mut registry = ToolRegistry::default();
    for tool in inventory(setting) {
        registry.register(Box::new(tool));
    }
    registry
}

fn call(registry: &ToolRegistry, name: &str, args: Value) -> ToolResponse {
    let request = json!({"id":1,"method":"tools/call","params":{"name":name,"arguments":args}});
    registry.dispatch(parse_tool_call(&request.to_string()).unwrap())
}

fn read(registry: &ToolRegistry, name: &str, args: Value) -> Value {
    match call(registry, name, args) {
        ToolResponse::Ok {
            command: None,
            json: Some(data),
            ..
        } => serde_json::from_str(&data).unwrap(),
        outcome => panic!("{outcome:?}"),
    }
}

#[test]
fn disabled_means_no_discovery_or_dispatch() {
    for setting in [None, Some("0"), Some("true")] {
        assert!(inventory(setting).is_empty());
        let registry = registry(setting);
        for kind in ALL {
            assert!(matches!(
                call(&registry, kind.name(), json!({})),
                ToolResponse::Err {
                    code: ToolErrorCode::UnknownTool,
                    ..
                }
            ));
        }
    }
    let descriptors = inventory(Some("1"));
    assert_eq!(
        descriptors.iter().map(DesignTool::name).collect::<Vec<_>>(),
        ["search_designs", "design_guide", "get_design"]
    );
    for tool in descriptors {
        let schema: Value = serde_json::from_str(tool.schema()).unwrap();
        assert_eq!(schema["name"], tool.name());
        assert_eq!(schema["annotations"]["readOnlyHint"], true);
        assert_eq!(schema["inputSchema"]["additionalProperties"], false);
    }
}

fn check_fields(value: &Value) {
    match value {
        Value::Object(map) => {
            for (key, value) in map {
                assert!(!matches!(
                    key.as_str(),
                    "root" | "path" | "aliases" | "url" | "src"
                ));
                check_fields(value);
            }
        }
        Value::Array(values) => values.iter().for_each(check_fields),
        Value::String(text) => {
            assert!(!text.contains("../") && !text.starts_with('/') && !text.contains("://"))
        }
        _ => {}
    }
}

#[test]
fn public_index_is_closed_and_search_returns_only_summaries() {
    let registry = registry(Some("1"));
    let hits = read(&registry, "search_designs", json!({}));
    assert_eq!(
        hits["items"]
            .as_array()
            .unwrap()
            .iter()
            .map(|item| item["id"].as_str().unwrap())
            .collect::<Vec<_>>(),
        [
            "saas-flagship-launch",
            "b2b-enterprise-solution",
            "agency-commercial-redesign",
            "ai-workspace-pricing-hub",
            "single-product-commerce",
            "local-premium-booking",
            "monograph-deck"
        ]
    );
    check_fields(&hits);
    for hit in hits["items"].as_array().unwrap() {
        let id = &hit["id"];
        assert!(hit.get("pattern").is_none());
        let item = read(&registry, "get_design", json!({"id":id}));
        let guide = read(&registry, "design_guide", json!({"category":id}));
        assert_eq!(item["id"], *id);
        assert_eq!(guide["layout"], item["pattern"]["sequence"][0]);
        assert!(guide["typography"].is_string());
        assert_eq!(
            item["pattern"]["document"].is_object(),
            id == designs::MONOGRAPH
        );
        check_fields(&item);
        check_fields(&guide);
    }
    for (category, count) in [("web-studio", 6), ("pro-deck", 1)] {
        assert_eq!(
            read(&registry, "search_designs", json!({"category":category}))["count"],
            count
        );
        check_fields(&read(
            &registry,
            "design_guide",
            json!({"category":category}),
        ));
    }
    let hits = read(&registry, "search_designs", json!({"query":"SAAS 定价"}));
    assert_eq!(hits["items"][0]["id"], "ai-workspace-pricing-hub");
    for query in ["unlisted-example", "unlisted-example SaaS", "user:custom"] {
        assert_eq!(
            read(&registry, "search_designs", json!({"query":query})),
            json!({"count":0,"items":[]})
        );
    }
}

#[test]
fn reject_unknown_arguments_ids_and_wrong_wire_types() {
    let registry = registry(Some("1"));
    for (tool, args) in [
        ("get_design", json!({})),
        ("get_design", json!({"id":"Monograph-deck"})),
        ("get_design", json!({"id":"user:monograph-deck"})),
        ("get_design", json!({"id":"monograph-deck","extra":"yes"})),
        ("design_guide", json!({"category":"other"})),
        (
            "design_guide",
            json!({"category":"web-studio","path":"book"}),
        ),
        ("search_designs", json!({"query":"   "})),
        ("search_designs", json!({"category":"unlisted"})),
        ("search_designs", json!({"query":"x".repeat(181)})),
        ("search_designs", json!({"root":"assets"})),
    ] {
        assert!(matches!(
            call(&registry, tool, args),
            ToolResponse::Err {
                code: ToolErrorCode::InvalidArgument,
                ..
            }
        ));
    }
    for args in [
        json!({"filePath":"elsewhere.op"}),
        json!({"query":3}),
        json!({"query":[]}),
    ] {
        assert!(parse_tool_call(
            &json!({"id":1,"method":"search_designs","params":args}).to_string()
        )
        .is_none());
    }
}
