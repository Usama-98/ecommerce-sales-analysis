"""Run the whole pipeline: generate -> validate/clean -> analyse."""
import subprocess, sys
for step in ["src/generate_data.py", "src/clean.py", "src/analysis.py"]:
    print(f"\n▶ {step}")
    subprocess.run([sys.executable, step], check=True, stdout=subprocess.DEVNULL if step.endswith("analysis.py") else None)
print("\n✅ Done. See reports/ for charts, results.json and the decision memo.")
