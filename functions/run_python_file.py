import os
import subprocess
from config import TIMEOUT

schema_run_python_file = {
    "type": "function",
    "function": {
        "name": "run_python_file",
        "description": "Executes a Python script and returns its standard output, standard error, and exit status",
        "parameters": {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Relative path of the Python file to execute"
                },
                "args": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "Optional command-line arguments to pass to the Python script"
                }
            },
            "required": ["file_path"],
        },
    },
}

def run_python_file(working_directory: str, file_path: str, args: list[str] | None = None) -> str:
    """
    Execute a Python file located within the specified working directory.

    Safety measures:
    - Only files inside `working_directory` may be executed.
    - Execution is limited to 30 seconds to prevent indefinite runtime.
    - The LLM may execute arbitrary code we palce (or it places) within the allowed directory.

    In a production system, code execution should occur inside an isolated
    container or virtual machine to prevent malicious code from affecting the
    host system. Additional safeguards would typically include CPU and memory
    limits, network restrictions, allow-lists of permitted operations, audit
    logging, and user approval before executing code.
    """
    try:
        abs_work_dir = os.path.abspath(working_directory)
        target_file = os.path.normpath(os.path.join(abs_work_dir, file_path))
    
        valid_target_file = os.path.commonpath([abs_work_dir, target_file]) == abs_work_dir
        if not valid_target_file:
            return f'Error: Cannot execute "{file_path}" as it is outside the permitted working directory'

        if not os.path.isfile(target_file):
            return f'Error: "{file_path}" does not exist or is not a regular file'
        
        if not file_path.endswith(".py"):
            return f'Error: "{file_path}" is not a Python file'

        # Commands to run on file
        command = ["python", target_file]
        if args:
            command.extend(args)

        ## Execute file as a separate operating-system process to isolate its execution
        ## and control its working directory, output, exit status, and timeout
        result = subprocess.run(
            command,
            cwd=abs_work_dir,
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
        )

        output = []

        if result.returncode != 0:
            output.append(f"Process exited with code {result.returncode}")

        if not result.stdout and not result.stderr:
            output.append("No output produced")

        if result.stdout:
            output.append(f"STDOUT:\n{result.stdout.rstrip()}")

        if result.stderr:
            output.append(f"STDERR:\n{result.stderr.rstrip()}")

        return "\n".join(output)

    except Exception as e:
        return f"Error: {e}"


