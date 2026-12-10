import tkinter as tk
from tkinter import messagebox


def get_user_inputs():
    result = {}

    def update_custom_entry():
        if action_choice.get() == "Custom":
            custom_time_entry.config(state="normal")
        else:
            custom_time_entry.delete(0, tk.END)
            custom_time_entry.config(state="disabled")

    def submit():
        try:
            inventory_slot_1 = int(slot_1_entry.get())
            inventory_slot_2 = int(slot_2_entry.get())
            object_count = int(object_count_entry.get())
            batch_size = int(batch_size_entry.get())
            break_every = int(break_every_entry.get())

            if not 0 <= inventory_slot_1 <= 27:
                raise ValueError(
                    "Inventory slot 1 must be between 0 and 27."
                )

            if not 0 <= inventory_slot_2 <= 27:
                raise ValueError(
                    "Inventory slot 2 must be between 0 and 27."
                )

            if object_count <= 0:
                raise ValueError(
                    "Object count must be greater than 0."
                )

            if not 1 <= batch_size <= 27:
                raise ValueError(
                    "Batch size must be between 1 and 27."
                )

            if break_every <= 0:
                raise ValueError(
                    "Break Every must be greater than 0."
                )

            if action_choice.get() == "Custom":
                action_time = float(custom_time_entry.get())

                if action_time <= 0:
                    raise ValueError(
                        "Custom action time must be greater than 0."
                    )
            else:
                action_time = float(action_choice.get())

            result["inventory_slot_1"] = inventory_slot_1
            result["inventory_slot_2"] = inventory_slot_2
            result["action_time"] = action_time
            result["object_count"] = object_count
            result["batch_size"] = batch_size
            result["chisel_bolts"] = chisel_bolts_var.get()
            result["break_every"] = break_every
            result["banking"] = banking_var.get()
            result["combine_2_items"] = combine_items_var.get()

            window.destroy()

        except ValueError as error:
            messagebox.showerror("Invalid input", str(error))

    window = tk.Tk()
    window.title("Script Settings")
    screen_width = window.winfo_screenwidth()
    screen_height = window.winfo_screenheight()

    window_width = 350
    window_height = 450

    # Position on right side, centered vertically
    x = screen_width - window_width - 20
    y = (screen_height - window_height) // 2

    window.geometry(f"{window_width}x{window_height}+{x}+{y}")
    window.resizable(False, False)

    padding = {
        "padx": 10,
        "pady": 5
    }

    # Inventory slot 1
    tk.Label(
        window,
        text="Inventory slot 1 (0-27):"
    ).grid(
        row=0,
        column=0,
        sticky="w",
        **padding
    )

    slot_1_entry = tk.Entry(window, width=10)
    slot_1_entry.insert(0, "0")
    slot_1_entry.grid(
        row=0,
        column=1,
        **padding
    )

    # Inventory slot 2
    tk.Label(
        window,
        text="Inventory slot 2 (0-27):"
    ).grid(
        row=1,
        column=0,
        sticky="w",
        **padding
    )

    slot_2_entry = tk.Entry(window, width=10)
    slot_2_entry.insert(0, "1")
    slot_2_entry.grid(
        row=1,
        column=1,
        **padding
    )

    # Action time
    tk.Label(
        window,
        text="Action time:"
    ).grid(
        row=2,
        column=0,
        sticky="nw",
        **padding
    )

    action_choice = tk.StringVar(value="1.8")

    action_frame = tk.Frame(window)
    action_frame.grid(
        row=2,
        column=1,
        sticky="w",
        **padding
    )

    action_options = [
        ("Option 1: 0.6 seconds - Herbs into vials", "0.6"),
        ("Option 2: 1.2 seconds - Gem Cutting, Feathering Arrows, Potion Making", "1.2"),
        ("Option 3: 1.8 seconds - Fletching Bows", "1.8"),
        ("Custom", "Custom")
    ]

    for text, value in action_options:
        tk.Radiobutton(
            action_frame,
            text=text,
            variable=action_choice,
            value=value,
            command=update_custom_entry
        ).pack(anchor="w")

    custom_time_entry = tk.Entry(
        action_frame,
        width=10,
        state="disabled"
    )
    custom_time_entry.pack(
        anchor="w",
        pady=(2, 0)
    )

    # Object count
    tk.Label(
        window,
        text="How many objects:"
    ).grid(
        row=3,
        column=0,
        sticky="w",
        **padding
    )

    object_count_entry = tk.Entry(window, width=10)
    object_count_entry.grid(
        row=3,
        column=1,
        **padding
    )

    # Batch size
    tk.Label(
        window,
        text="Batch size (1-27):"
    ).grid(
        row=4,
        column=0,
        sticky="w",
        **padding
    )

    batch_size_entry = tk.Entry(window, width=10)
    batch_size_entry.insert(0, "27")
    batch_size_entry.grid(
        row=4,
        column=1,
        **padding
    )

    # Chisel bolts
    chisel_bolts_var = tk.BooleanVar(value=False)

    tk.Checkbutton(
        window,
        text="Chisel bolts?",
        variable=chisel_bolts_var
    ).grid(
        row=5,
        column=0,
        columnspan=2,
        sticky="w",
        **padding
    )

    # Break every
    tk.Label(
        window,
        text="Break every:"
    ).grid(
        row=6,
        column=0,
        sticky="w",
        **padding
    )

    break_every_entry = tk.Entry(window, width=10)
    break_every_entry.insert(0, "50")
    break_every_entry.grid(
        row=6,
        column=1,
        **padding
    )

    # Banking
    banking_var = tk.BooleanVar(value=False)

    tk.Checkbutton(
        window,
        text="Banking?",
        variable=banking_var
    ).grid(
        row=7,
        column=0,
        columnspan=2,
        sticky="w",
        **padding
    )

    # Combine 2 items
    combine_items_var = tk.BooleanVar(value=False)

    tk.Checkbutton(
        window,
        text="Combine 2 items?",
        variable=combine_items_var
    ).grid(
        row=8,
        column=0,
        columnspan=2,
        sticky="w",
        **padding
    )

    # Start button
    tk.Button(
        window,
        text="Start",
        command=submit,
        width=12
    ).grid(
        row=9,
        column=0,
        columnspan=2,
        pady=12
    )

    window.mainloop()

    return result


settings = get_user_inputs()

inventory_slot_1 = settings["inventory_slot_1"]
inventory_slot_2 = settings["inventory_slot_2"]
action_time = settings["action_time"]
object_count = settings["object_count"]
batch_size = settings["batch_size"]
chisel_bolts = settings["chisel_bolts"]
break_every = settings["break_every"]
banking = settings["banking"]
combine_2_items = settings["combine_2_items"]

print("Inventory slot 1:", inventory_slot_1)
print("Inventory slot 2:", inventory_slot_2)
print("Action time:", action_time)
print("Object count:", object_count)
print("Batch size:", batch_size)
print("Chisel bolts:", chisel_bolts)
print("Break every:", break_every)
print("Banking:", banking)
print("Combine 2 items:", combine_2_items)

# Continue the rest of the script here.