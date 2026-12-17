import glob

for f in glob.glob("*-ai-agent/backend/llm_service.py"):
    with open(f, "r", encoding="utf-8") as fh:
        content = fh.read()
    
    # Fix list_models return
    content = content.replace("return self.available", "return model_names if self.available else []")
    
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(content)
    print("Fixed list_models in:", f)

print("All llm_service.py fixed!")
