import yaml
import win32gui
import core

import functions2 as f2
import runtime_vars as v


def gfindWindow(data):  # Find window name and set as active
    global hwnd
    hwnd = win32gui.FindWindow(None, data)
    if hwnd == 0:
        raise Exception(f"Unable to find window: {data}")
    win32gui.SetActiveWindow(hwnd)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)

with open("pybot-config.yaml", "r") as yamlfile:
    data = yaml.load(yamlfile, Loader=yaml.FullLoader)

try:
    gfindWindow(data[0]['Config']['client_title'])
except Exception as e:
    print(e)
    core.printWindows()
    exit()

try:
    x_win, y_win, w_win, h_win = core.getWindow(data[0]['Config']['client_title'])
except Exception as e:
    print(e)
    core.printWindows()
    exit()

def next_step(next = f2.BLUE_BGR):
    if f2.expanding_color_search(next):
        print('We found and clicked the obstacle: ', next)
        return True
    else:
        return False
def reset():
    pass

if __name__ == "__main__":
    f2.click_color_bgr_in_region(f2.PURPLE_BGR, region=f2.SEARCH_REGION_2)[0]