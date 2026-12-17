
# Shared window variables
hwnd = None
x_win, y_win, w_win, h_win = None, None, None, None


def gfindWindow(data):
    global hwnd

    hwnd = win32gui.FindWindow(None, data)

    if not hwnd:
        raise RuntimeError(f"Window not found: {data}")

    win32gui.SetActiveWindow(hwnd)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)

    # Get actual window and client dimensions
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    _, _, client_w, client_h = win32gui.GetClientRect(hwnd)
    client_x, client_y = win32gui.ClientToScreen(hwnd, (0, 0))

    # Target client dimensions and origin from VM
    target_w, target_h = 849, 822
    target_x, target_y = 8, 0

    # Calculate corrections
    new_x = left + target_x - client_x
    new_y = top + target_y - client_y
    new_w = (right - left) + target_w - client_w
    new_h = (bottom - top) + target_h - client_h

    win32gui.MoveWindow(hwnd, new_x, new_y, new_w, new_h, True)

    return hwnd


def startup(config_path="pybot-config.yaml"):
    global hwnd, x_win, y_win, w_win, h_win

    # Load configuration
    with open(config_path, "r") as yamlfile:
        data = yaml.safe_load(yamlfile)

    client_title = data[0]['Config']['client_title']

    # Find and initialize window
    try:
        hwnd = gfindWindow(client_title)

        x_win, y_win, w_win, h_win = core.getWindow(client_title)

    except Exception as e:
        print(f"Unable to initialize window: {client_title}")
        print(f"Error: {e}")
        core.printWindows()
        raise

    print(f"Successfully initialized: {client_title}")

    return x_win, y_win, w_win, h_win