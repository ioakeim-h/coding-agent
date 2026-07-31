import os
import sys
import argparse
from dotenv import load_dotenv

from openai import OpenAI
from openai.types.chat import ChatCompletion

from prompts import system_prompt
from call_function import available_functions, call_function

from config import MAX_AGENT_STEPS

def main() -> None:
    load_dotenv()

    args = parse_args()
    client = create_client()

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": args.user_prompt},
    ]

    if args.verbose:
        print(f"User prompt: {args.user_prompt}\n")

    answer, tokens = run_agent(client, messages, args.verbose)
    print("Total token usage:", tokens)
    print("Response:")
    print(answer) 


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="AI Code Assistant")
    parser.add_argument("user_prompt", type=str, help="Prompt to send to the LLM")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose output")
    return parser.parse_args()


def create_client() -> OpenAI:
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY environment variable not set")
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
    )


def run_agent(client: OpenAI, messages: list, verbose: bool) -> tuple[str, int]:
    """
    Implements an agent feedback loop where the model can use tools,
    receive their results, and continue reasoning until it produces a final answer.

    MAX_AGENT_STEPS limits iterations to prevent excessive token usage.

    Workflow:
        1. Model decides whether tools are needed.
        2. If tools are requested, execute them.
        3. Send tool results back to the model.
        4. Model uses the results to decide the next action.
        5. Stop when the model returns a final response.
    
    If no tools are needed, the model response is already the final answer.
    """
    token_usage = 0
    for _ in range(MAX_AGENT_STEPS):
        response = run_model(client, messages, available_functions)

        # Count tokens for every API turn
        prompt_tokens, response_tokens = count_token_usage(response)
        token_usage += prompt_tokens + response_tokens

        if verbose:
            print("Prompt tokens:", prompt_tokens)
            print("Response tokens:", response_tokens)
            print("Total tokens:", token_usage)

        # Append the model's response to preserve conversation context for future iterations
        # Order matters in OpenAI-style APIs: append the assistant message first, then its tool responses (if any)
        message = response.choices[0].message

        # Convert to dict to align with tool_calls messages
        messages.append(message.model_dump()) 

        # If model requested tool calls, execute the functions and store their results to send back to the model
        if tool_calls := execute_tools(response, verbose):
            messages.extend(tool_calls)

        else:
            # Loop ends when model does not request any more tool calls
            return message.content or "", token_usage

    # In a production system with a UI, you would not use sys.exit() inside the agent logic. 
    # The agent should report the failure back to the application layer, which decides how to present it.
    sys.exit("Error: maximum agent steps reached without receiving a response from the model")


def run_model(client: OpenAI, messages: list, tools: list) -> ChatCompletion:
    return client.chat.completions.create(
        model="openrouter/free",
        messages=messages,
        tools=tools,
        # temperature=0 # controls response randomness
    )


def count_token_usage(response: ChatCompletion) -> tuple[int, int]:
    usage = response.usage
    if not usage:
        raise RuntimeError("Token usage information was not returned by the API response")
    return usage.prompt_tokens, usage.completion_tokens


def execute_tools(response: ChatCompletion, verbose: bool) -> list[dict] | None:
    message = response.choices[0].message

    if message.tool_calls:

        result: list[dict] = []
        for tool_call in message.tool_calls:
            tool_message: dict = call_function(tool_call, verbose)

            # Content contains the function's result
            if not tool_message.get("content"):
                raise KeyError('Dictionary key "content" is either missing or empty')

            if verbose:
                print(f"-> {tool_message['content']}")

            result.append(tool_message)

        return result
    return None


if __name__ == "__main__":
    main()
