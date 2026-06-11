import os
import sys
import subprocess
from dotenv import load_dotenv

# 1. Load environment variables from .env file
load_dotenv()

# 2. Get arguments passed to this script
dbt_args = sys.argv[1:]

# 3. Build dbt command pointing to local profiles directory
# We point to the parent dbt virtual environment to reuse the installed packages
cmd = ["..\\project_1_snowflake_dbt\\venv_dbt\\Scripts\\dbt"] + dbt_args + ["--profiles-dir", "."]

# 4. Execute the command in the shell
print(f"Running command: {' '.join(cmd)}")
result = subprocess.run(cmd, shell=True)

# 5. Exit with the dbt exit code
sys.exit(result.returncode)
