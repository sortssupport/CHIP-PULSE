with open('backend/agents/flasher-ai-agent/backend/ide_service.py', 'r', encoding='utf-8') as f:
    content = f.read()

bad_block = """        # 6. Check for unclosed braces '{' vs '}'
        open_braces = sum(line.count('{') for line in fixed_lines)
        close_braces = sum(line.count('}') for line in fixed_lines)
        if open_braces > close_braces:
            diff = open_braces - close_braces
            for _ in range(diff):
                fixed_lines.append("}")
            issues.append({
                "title": "Missing Closing Brace(s)",
                "severity": "critical",
                "file": target_file,
                "line": len(fixed_lines),
                "description": f"Encountered {open_braces} opening '{{' but only {close_braces} closing '}}' braces. Code reaches end-of-file inside an unclosed block.",
                "fix": f"Appended {diff} missing closing '}}' at the end of the file."
            })

"""

# Remove bad_block everywhere
count = content.count(bad_block)
print(f"Found bad_block {count} times")
content = content.replace(bad_block, "")

# Now find def _deep_rule_based_analyze and put it ONLY there
func_idx = content.find("def _deep_rule_based_analyze")
if func_idx != -1:
    # find the return statement inside _deep_rule_based_analyze
    ret_idx = content.find("        return {", func_idx)
    if ret_idx != -1:
        content = content[:ret_idx] + bad_block + content[ret_idx:]
        print("Inserted bad_block into _deep_rule_based_analyze")

with open('backend/agents/flasher-ai-agent/backend/ide_service.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Done cleaning ide_service.py")
