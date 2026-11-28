import asyncio
import pytest

import llm


class FakeConnection:
    def __init__(self):
        self.events=[]

    async def send(self,event):
        self.events.append(event)


def test_realtime_benchmark_requires_confirmation_and_enforces_response_limit(monkeypatch):
    monkeypatch.setenv('MOCK','0')
    monkeypatch.setenv('OPENAI_API_KEY','not-a-real-key')
    with pytest.raises(ValueError):
        llm.RealtimeBenchmark(confirm=False,max_responses=1)
    async def exercise():
        benchmark=llm.RealtimeBenchmark(confirm=True,max_responses=1)
        connection=FakeConnection()
        try:
            await benchmark.send(connection,{'type':'response.create'})
            with pytest.raises(RuntimeError):
                await benchmark.send(connection,{'type':'response.create'})
            assert benchmark.responses_started==1 and len(connection.events)==1
        finally:
            await benchmark.close()
    asyncio.run(exercise())


def test_realtime_benchmark_refuses_mock_mode(monkeypatch):
    monkeypatch.setenv('MOCK','1')
    with pytest.raises(ValueError):
        llm.RealtimeBenchmark(confirm=True,max_responses=1)


def test_failed_budget_checkpoint_prevents_model_request(monkeypatch):
    monkeypatch.setenv('MOCK','0')
    monkeypatch.setenv('OPENAI_API_KEY','not-a-real-key')
    def fail_checkpoint(_count):
        raise OSError('checkpoint failed')
    async def exercise():
        benchmark=llm.RealtimeBenchmark(confirm=True,max_responses=1,on_response_start=fail_checkpoint)
        connection=FakeConnection()
        try:
            with pytest.raises(OSError):
                await benchmark.send(connection,{'type':'response.create'})
            assert not connection.events
            assert benchmark.responses_started==1
        finally:
            await benchmark.close()
    asyncio.run(exercise())
