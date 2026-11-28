EMAIL_ADDRESS_KEY = "emailAddress"


def find_string(tool_output: object, key: str) -> str | None:
    if isinstance(tool_output, dict):
        if isinstance(tool_output.get(key), str):
            return tool_output[key]
        nested_values = list(tool_output.values())
    elif isinstance(tool_output, list):
        nested_values = tool_output
    else:
        return None
    for nested_value in nested_values:
        found = find_string(nested_value, key)
        if found is not None:
            return found
    return None


def profile_email(tool_output: object) -> str | None:
    return find_string(tool_output, EMAIL_ADDRESS_KEY)
