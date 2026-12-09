"""Run the whole pipeline: generate -> clean -> analyse."""
import subprocess, sys
for step in ["src/generate_data.py", "src/clean.py", "src/analysis.py"]:
    print(f"\n▶ {step}")
    subprocess.run([sys.executable, step], check=True)
print("\n✅ Done. See reports/ for charts, Excel workbook and data-quality log.")
