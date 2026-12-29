import win32gui
import yaml
import platform
global hwnd
hwnd = 0

with open("pybot-config.yaml", "r") as yamlfile:
    data = yaml.load(yamlfile, Loader=yaml.FullLoader)
    
def findWindow_Linux(data):
    import subprocess
    subprocess.call(["xdotool", "search", "--name", data, "windowfocus", "%2"])
    subprocess.call(["xdotool", "getwindowfocus", "windowmove", "0", "0"])
    subprocess.call(["xdotool", "getwindowfocus", "windowsize", "865", "830"])

    
def getWindow_Linux(data):
    import subprocess
    subprocess.call(["xdotool", "search", "--name", data, "windowfocus", "%2"])
    rect = subprocess.call(["xdotool", "getwindowfocus", "getwindowgeometry"])
    # Take care of borders for finding character
    x = rect[0]
    # 30 is the amount of pixels in the client top border
    y = rect[1] + 30
    # 50 is the amount of pixels in the client side border
    w = rect[2] - x - 50
    h = rect[3] - y - 30
    # Find center
    #print('window width:', w, 'window height:', h)
    return x, y, w, h
    
def findWindow_runelite():  # find window name returns PID of the window
    global hwnd
    hwnd = win32gui.FindWindow(None, "RuneLite")
    # hwnd = win32gui.GetForegroundWindow()860
    #print('findWindow:', hwnd)
    win32gui.SetActiveWindow(hwnd)
    # win32gui.ShowWindow(hwnd)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)

def findWindow_openosrs():  # find window name returns PID of the window
    global hwnd
    hwnd = win32gui.FindWindow(None, "OpenOSRS")
    # hwnd = win32gui.GetForegroundWindow()860
    #print('findWindow:', hwnd)
    win32gui.SetActiveWindow(hwnd)
    # win32gui.ShowWindow(hwnd)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)

def game_window(title="RuneLite"):
    """The RuneLite window, or 0. The account's name can be behind the title ("RuneLite - Name",
    its "Show display name in title" setting). With several of those open: the front one."""
    exact = win32gui.FindWindow(None, title)
    if exact:
        return exact
    found = []

    def handler(window, _):
        text = win32gui.GetWindowText(window) or ""
        if win32gui.IsWindowVisible(window) and text.startswith(title + " - ") and "Launcher" not in text:
            found.append(window)
    win32gui.EnumWindows(handler, None)                # front to back
    # A web page about RuneLite has a title like that too; the game is a Java window
    java = [window for window in found if win32gui.GetClassName(window).startswith("SunAwt")]
    return (java or found or [0])[0]

def findWindow(data):  # find window name returns PID of the window
    global hwnd
    hwnd = game_window(data)
    # hwnd = win32gui.GetForegroundWindow()860
    #print('findWindow:', hwnd)
    win32gui.SetActiveWindow(hwnd)
    # win32gui.ShowWindow(hwnd)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)
    
def getWindow(data):  # find window name returns PID of the window
    global hwnd
    import os
    # With several clients open, the rotation runner says which one (OSRS_CLIENT_HWND)
    hwnd = int(os.environ.get('OSRS_CLIENT_HWND') or 0) or game_window(data)
    # hwnd = win32gui.GetForegroundWindow()860
    #print('findWindow:', hwnd)
    try:
        win32gui.SetActiveWindow(hwnd)
        win32gui.SetForegroundWindow(hwnd)
    except Exception:
        pass                             # Windows doesn't always allow it; the position is still right
    rect = win32gui.GetWindowRect(hwnd)
    # Take care of borders for finding character
    x = rect[0]
    # 30 is the amount of pixels in the client top border
    y = rect[1] + 30
    # 50 is the amount of pixels in the client side border
    w = rect[2] - x - 50
    h = rect[3] - y - 30
    # Find center
    #print('window width:', w, 'window height:', h)
    return x, y, w, h

def printWindows():
    def winEnumHandler(hwnd, ctx):
        if win32gui.IsWindowVisible(hwnd):
            if win32gui.GetWindowText(hwnd) is not None and win32gui.GetWindowText(hwnd) != '':
                print(win32gui.GetWindowText(hwnd))

    win32gui.EnumWindows(winEnumHandler, None)

print('Operating system:', platform.system())
if platform.system() == 'Linux' or platform.system() == 'Mac':
    try:
        findWindow_Linux(data[0]['Config']['client_title'])
    except BaseException:
        print("unable to find window:", data[0]['Config']['client_title'], "please see list of window names below:")
        printWindows()
        pass
else:
    try:
        findWindow(data[0]['Config']['client_title'])
    except BaseException:
        print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
        printWindows()
        pass
