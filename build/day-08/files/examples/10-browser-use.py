from browser_use import Agent, Browser, ChatOpenAI

agent = Agent(
    "Открой https://example.com и сообщи заголовок страницы.",
    llm=ChatOpenAI("gpt-6-luna"),
    browser=Browser("chromium"),
)
result = agent.run_sync()
print(result.final_result())
