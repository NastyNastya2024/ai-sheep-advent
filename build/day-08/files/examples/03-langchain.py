from langchain.chat_models import init_chat_model

model = init_chat_model("openai:gpt-5.5")
result = model.invoke("Объясни простыми словами, что такое RAG.")
print(result.content)
