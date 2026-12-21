"""Local source registry. Citations are never dereferenced."""


def cite(source):
    return f"{source['name']}  {source['date']}    {source['url']}"


def references(deck, slide):
    refs = [cite(deck["sources"][key]) for key in slide["refs"]]
    if "photo" in slide:
        refs.append("原创图形  " + deck["photos"][slide["photo"]]["subject"])
    return refs


def footer(deck, slide):
    refs = references(deck, slide)
    if "basis" in slide:
        refs.insert(
            0, slide["basis"] + "    " + deck["organization"] + "    " + deck["asOf"]
        )
    return "\n".join(refs) or deck["organization"]
