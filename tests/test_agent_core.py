from unittest.mock import patch

import requests
from core import AgentCore


def make_agent(tools=None):
    return AgentCore(
        model="qwen2.5",
        base_url="http://localhost:11434",
        tools=tools,
        max_iterations=2,
        temperature=0.2,
    )


def test_agent_core_attributes():
    agent = make_agent()
    assert agent.model == "qwen2.5"
    assert agent.base_url == "http://localhost:11434"
    assert agent.max_iterations == 2
    assert agent.temperature == 0.2
    assert len(agent.messages) == 1
    assert agent.messages[0]["role"] == "system"


def test_tool_definitions():
    agent = make_agent()
    names = [t["function"]["name"] for t in agent.tool_definitions]
    assert names == [
        "list_files",
        "read_file",
        "write_file",
        "delete_file",
        "run_python",
    ]


@patch.object(requests, "post")
def test_request_model_posts_and_returns(mock_post):
    mock_response = requests.Response()
    mock_response.status_code = 200
    mock_response._content = (
        b'{"message": {"role": "assistant", "content": "Resposta do modelo"}}'
    )
    mock_post.return_value = mock_response

    agent = make_agent()
    message = agent.request_model()

    mock_post.assert_called_once()
    args, kwargs = mock_post.call_args
    assert args[0] == "http://localhost:11434/api/chat"
    assert kwargs["json"]["model"] == "qwen2.5"
    assert kwargs["json"]["stream"] is False
    assert message == {"role": "assistant", "content": "Resposta do modelo"}


@patch.object(requests, "post")
def test_chat_returns_answer_without_tool_calls(mock_post):
    mock_response = requests.Response()
    mock_response.status_code = 200
    mock_response._content = (
        b'{"message": {"role": "assistant", "content": "Tudo pronto."}}'
    )
    mock_post.return_value = mock_response

    agent = make_agent()
    answer = agent.chat("Olá")

    assert answer == "Tudo pronto."
    assert agent.messages[-1]["role"] == "assistant"


@patch.object(requests, "post")
def test_chat_respects_max_iterations(mock_post):
    mock_response = requests.Response()
    mock_response.status_code = 200
    mock_response._content = (
        b'{"message": {"role": "assistant", '
        b'"tool_calls": [{"function": {"name": "run_python", "arguments": {}}}]}}'
    )
    mock_post.return_value = mock_response

    agent = make_agent()
    answer = agent.chat("executa algo")
    assert "Limite de iterações atingido" in answer
