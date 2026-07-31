import os
import json
import argparse
from dotenv import load_dotenv

from openai import OpenAI
from openai.types.chat import ChatCompletion

from prompts import system_prompt
from call_function import available_functions, call_function

from config import MAX_AGENT_STEPS

def main() -> None:
    parser = argparse.ArgumentParser(description="AI Code Assistant")
    parser.add_argument("user_prompt", type=str, help="Prompt to send to the LLM")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose output")
    args = parser.parse_args()

    load_dotenv()
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY environment variable not set")

    client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": args.user_prompt},
    ]
    if args.verbose:
        print(f"User prompt: {args.user_prompt}\n")

    # Feedback loop: the agent iterates until the task is done, then provides a final response
    # Limited iterations to prevent excessive token usage
    for _ in range(MAX_AGENT_STEPS):
        generate_content(client, messages, available_functions, args.verbose)


def generate_content(client: OpenAI, messages: list, tools: list, verbose: bool) -> None:
    response = client.chat.completions.create(
        model="openrouter/free",
        messages=messages,
        tools=tools,
        # temperature=0 # controls response randomness
    )
    prompt_tokens, response_tokens = count_token_usage(response)
    answer = get_model_answer(response)

    # Check if the model requested tool calls
    # If so, execute the functions and store their results to send back to the model
    if tool_calls := get_function_calls(response, verbose):
        pass

        

    else:
        if verbose:
            print("Prompt tokens:", prompt_tokens)
            print("Response tokens:", response_tokens)
        print("Response:")
        print(answer) 


def count_token_usage(response: ChatCompletion) -> tuple[int, int]:
    usage = response.usage
    if not usage:
        raise RuntimeError("Token usage information was not returned by the API response")
    return usage.prompt_tokens, usage.completion_tokens


def get_model_answer(response: ChatCompletion) -> str | None:
    return response.choices[0].message.content


def get_function_calls(response: ChatCompletion, verbose: bool) -> str | None:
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
