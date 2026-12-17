import pyautogui
import win32gui
import time
import yaml
import core
import functions2 as f2
import runtime_vars as v
import random
import test2
from runtime_vars import amount_to_do


test2.startup()
print("Window bounds:", win32gui.GetWindowRect(test2.hwnd))
print("Client bounds:", win32gui.GetClientRect(test2.hwnd))
print("Client origin:", win32gui.ClientToScreen(test2.hwnd, (0, 0)))