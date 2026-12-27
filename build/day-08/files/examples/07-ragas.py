import asyncio
from openai import AsyncOpenAI
from ragas.metrics import DiscreteMetric
from ragas.llms import llm_factory

llm = llm_factory("gpt-4o-mini", client=AsyncOpenAI())

metric = DiscreteMetric(
    name="faithfulness",
    allowed_values=["supported", "unsupported"],
    prompt="""Проверь, подтверждается ли ответ контекстом.
Контекст: {context}
Ответ: {response}
Верни только supported или unsupported."""
)

async def main():
    score = await metric.ascore(
        llm=llm,
        context="Доставка занимает два рабочих дня.",
        response="Доставка занимает два рабочих дня."
    )
    print(score.value, score.reason)

asyncio.run(main())
