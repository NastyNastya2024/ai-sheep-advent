from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class State(TypedDict):
    text: str
    words: int

def count_words(state: State):
    return {"words": len(state["text"].split())}

builder = StateGraph(State)
builder.add_node("count", count_words)
builder.add_edge(START, "count")
builder.add_edge("count", END)
graph = builder.compile()

print(graph.invoke({"text": "Собираем первого AI-агента", "words": 0}))
