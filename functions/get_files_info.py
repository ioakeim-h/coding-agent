import os

"""
Defines the tool schema that is provided to the LLM.

The OpenAI SDK expects tools to be described using a JSON schema format:
a function with a name, description, and parameters that tell the model
how it can call the function.

The LLM only receives the parameters defined in this schema. The
`working_directory` argument is intentionally excluded because it is
controlled by the application, not by the model. This prevents the LLM
from changing the allowed execution scope or accessing files outside the
permitted directory.
"""

schema_get_files_info = {
    "type": "function",
    "function": {
        "name": "get_files_info",
        "description": "Lists files in a specified directory relative to the working directory, providing file size and directory status",
        "parameters": {
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": "Directory path to list files from, relative to the working directory (default is the working directory itself)",
                },
            },
        },
    },
}

def get_files_info(working_directory: str, directory: str = ".") -> str:
    """
    Lists the contents of a directory and displays metadata for each file, such as its name and size.
    Accepts a directory path.
    Returns a string representation of the contents of that directory for the LLM to read.

    The requested directory must resolve to a path within the working_directory
    that we allow the agent to use, preventing access to files outside the permitted scope.
    """
    try:        
        abs_work_dir = os.path.abspath(working_directory)
        target_dir = os.path.normpath(os.path.join(abs_work_dir, directory))
    
        valid_target_dir = os.path.commonpath([abs_work_dir, target_dir]) == abs_work_dir
        if not valid_target_dir:
            return f'Error: Cannot list "{directory}" as it is outside the permitted working directory'

        if not os.path.isdir(target_dir):
            return f'Error: "{directory}" is not a directory'
        
        info = []
        for file in os.listdir(target_dir):
            file_path = os.path.join(target_dir, file)
            info.append(f"- {file}: file_size={os.path.getsize(file_path)} bytes, is_dir={os.path.isdir(file_path)}")
        return "\n".join(info)
    
    except Exception as e:
        return f"Error: {e}"