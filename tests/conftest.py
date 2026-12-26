import os

# Lets the window tests run on machines without a display.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
