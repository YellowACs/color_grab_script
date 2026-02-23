import platform #Used to check if windows or other
import time #Time for Delays to Avoid Interference
import numpy as np #Math Stuff
import tkinter as tk #GUI TBD
from pynput import mouse #Input Stuff - Mouse
from PIL import ImageGrab #Root Stuff - Screenshot
from PIL import ImageColor
import threading #Imports threading to allow multiple thread running
from pathlib import Path #Imports tools to manage Windows files
import os #Imports os to manage working directory of script
from datetime import datetime #Imports module to interact with clock
from tkinter import filedialog #Imports GUI for selecting a directory from user input
from tkinter import ttk #Import more GUI elements, particularly those for dropdown boxes
import json #Imports ability to manage JSON files

"""Consider replacing blunt background select with popup menu for either screen select or entering rgb/hex values"""

#Matrix to convert linear adobe RGB to XYZ
xyz_convert = np.array([
    [0.4124564,0.3575751,0.1804375],
    [0.2126729,0.7151522,0.072175],
    [0.0193339,0.119192,0.9503041]
])
xyz_d65 = np.array([0.95047,1.00,1.08883]) #Values considered human extreme color values for XYZ



def calc_lab(srgb1=None, srgb2=None):

    """math"""
    # Combines initial and final color values and converts to combined array, /255 linearizes
    if srgb1 is None and srgb2 is None:
        raise ValueError("Both sRGB inputs are empty")
    else:
        srgb = [srgb1, srgb2]
        srgb = [item for item in srgb if item is not None]
        linear_color_srgb = np.array(srgb) / 255

    # Converts linear sRGB to linear Adobe
    linear_color_adobe = np.where(
        linear_color_srgb > 0.04045,
        ((linear_color_srgb + 0.055) / 1.055) ** 2.4,
        linear_color_srgb / 12.92
    )

    # Calculates spacial color dimensions
    xyz = (xyz_convert @ linear_color_adobe.T).T

    # Determines ratio to human perceived dimensions
    ratios = xyz / xyz_d65

    # Calculates functions for conversion to L*a*b
    f_ratios = np.where(
        ratios > 0.008856,
        ratios ** (1 / 3),
        7.787 * ratios + (16 / 116)
    )

    # Converts to L*a*b
    if srgb1 is not None:
        l1, a1, b1 = 116 * f_ratios[0, 1] - 16, 500 * (f_ratios[0, 0] - f_ratios[0, 1]), 200 * (
                f_ratios[0, 1] - f_ratios[0, 2])
    else:
        l1, a1, b1 = None, None, None
    if srgb2 is not None:
        l2, a2, b2 = 116 * f_ratios[1, 1] - 16, 500 * (f_ratios[1, 0] - f_ratios[1, 1]), 200 * (
                f_ratios[1, 1] - f_ratios[1, 2])
    else:
        l2, a2, b2 = None, None, None
    """end"""

    returnables = [l1, a1, b1, l2, a2, b2]
    return [item for item in returnables if item is not None]


#Class to run primary functions and variables related to manipulating color values
class ColorCompareApp:
    #Initializes class when created
    def __init__(self, master):
        """WINDOW VARS"""
        #Master window call and title
        self.root = master #Defines application name
        self.root.title("Color Compare") #Gives application window a title

        #Window dimensions
        self.init_width = 800 #Define width of initial color app window
        self.init_height = 200 #Define height of initial color app window
        self.init_geometry = f'{self.init_width}x{self.init_height}'
        self.root.geometry(self.init_geometry) #Define dimensions of color app window

        #Applies weighting to rows/columns to make GUI scale with window size
        for i in range(8): self.root.columnconfigure(i, weight=1)
        self.root.rowconfigure(2, weight=1)
        """END"""

        """PREDEFINE VARS"""
        #Defines starting values for various color functions
        self.color_srgb_dictionary: dict[int, tuple[int, ...]] = {1: (), 2: ()} #Stores sRGB values
        self.color_hex_dictionary: dict[int, str] = {1: "", 2: ""}  # Stores Hex values
        self.comparison_order = 1 #Keeps track of how many comparisons have been made

        self.overlay = None #Pre defines overlay to ensure code has something to work with

        #Mouse Select
        self.select_continue = False #Keeps track of whether the user selected a color or canceled the select action
        self.mouse_click_event = threading.Event() #Makes sure app knows the mouse even is running as another thread
        self.last_mouse_pos = (0, 0) #Defines mouse position last selected to avoid potential issues being called when there is none
        """END"""

        """ORGANIZATION GUI ELEMENTS"""
        self.col1_frame = tk.Frame(self.root, borderwidth=0, highlightthickness=0)
        self.col1_frame.grid(row=1, column=2, rowspan=4, sticky="nsew", padx=10, ipadx=5)

        self.col1_frame.columnconfigure(0, weight=1)

        self.col2_frame = tk.Frame(self.root, borderwidth=0, highlightthickness=0)
        self.col2_frame.grid(row=1, column=6, rowspan=4, sticky="nsew", padx=10, ipadx=5)

        self.col2_frame.columnconfigure(0, weight=1)

        for frame in [self.col1_frame, self.col2_frame]:
            frame.rowconfigure(1, weight=20)  # Button row
            frame.rowconfigure(2, weight=100)  # Circle row (Eats almost all space)
            frame.rowconfigure(3, weight=20)  # SRGB box
            frame.rowconfigure(4, weight=20)  # Hex box
        """END"""

        """VISUAL GUI ELEMENTS"""
        #Sets header text in window
        self.label = tk.Label(root, text="Last Comparison: ")
        self.label.grid(row=0, column=4, padx=5, pady=5, ipadx=5)

        #Makes circles to show color selected
        """default values (px=0, py=0, circle_padding=0, canvas_padding=0, padding=0, radius=0.5, ipx="0", ipy="0", sticky="nsew", fill="gray", outline="black", circle_border_width=0, canvas_border_width=0, highlight_thickness = 0)"""
        self.circle_canvas_1 = ColorCircle(self.col1_frame, row=2, column=1, px=5, py=5, circle_padding=5, canvas_padding=5, radius=10)
        self.circle_canvas_2 = ColorCircle(self.col2_frame, row=2, column=1, px=5, py=5, circle_padding=5, canvas_padding=5, radius=10)
        """END"""

        """GUI INTERACT ELEMENTS"""
        #Makes color select buttons
        """default values (px=0, py=0, color_id=-1, button_id="", width=1, height=1, ipx=0, ipy=0, sticky="ew")"""
        self.button_1 = ColorButton(self.col1_frame, text="Pick Color 1", row=1, column=1, px=5, py=5, color_id=1, button_id="gen_color_button", width=15)
        self.button_2 = ColorButton(self.col2_frame, text="Pick Color 2", row=1, column=1, px=5, py=5, color_id=2, button_id="gen_color_button", width=15)
        self.background_button = ColorButton(self.root, text=f"Pick\nBG", row=0, column=0, px=5, ipx=10, color_id=0, button_id="background_button", sticky="nsew")

        #Makes button to compare colors
        """default values (px=0, py=0, width=1, height=1, ipx=0, ipy=0, sticky="nsew")"""
        self.button_compare = CompareButton(self.root, text="Compare Colors", row=2, column=4, px=5, py=5)

        #Makes text boxes for sRGB or Hex value inputs/outputs
        """default values (width=1, px=0, py=0, ipx=0, ipy=0, type_id="", color_id=-1, sticky='ew')"""
        self.srgb_box_1 = TextBox(self.col1_frame, row=3, column=1, width=10, px=5, py=5, type_id="srgb", color_id=1)
        self.hex_box_1 = TextBox(self.col1_frame, row=4, column=1, width=10, px=5, py=5, type_id="hex", color_id=1)
        self.srgb_box_2 = TextBox(self.col2_frame, row=3, column=1, width=10, px=5, py=5, type_id="srgb", color_id=2)
        self.hex_box_2 = TextBox(self.col2_frame, row=4, column=1, width=10, px=5, py=5, type_id="hex", color_id=2)

        #Button to change directory
        """default values (px=0, py=0, width=1, height=1, ipx=0, ipy= 0, sticky="nsew")"""
        self.button_history_change = HistoryButton(self.root, row=0, column=1, text="History Directory", width=15, height=1)

        self.options = ["Windowed", "Maximized"]

        #Makes combobox to select maximized or fullscreen display
        """default values (values="", state="readonly", width=1, px=0, py=0, ipx=0, ipy=0, sticky='ew')"""
        self.combo = ComboBox(self.root, values=self.options, row=0, column=7, px= 5, py=5, width=20, sticky="ew")
        """END"""

        """ICON CALL PATH"""
        #Finds image location based on absolute paths
        base_path = os.path.dirname(os.path.abspath(__file__))
        icon_path = os.path.join(base_path, "Art", "Wheel Icon.ico")
        self.root.iconbitmap(icon_path) #Sets icon of window
        """END"""

        """USER DATA/HISTORY PATHS"""
        self.local_appdata_path = os.getenv('LOCALAPPDATA') #Findas absolute local app data folder
        self.save_directory = Path(os.path.join(self.local_appdata_path, 'ColorCompare')) # Joins to get the direct to use for saving all fundamental additional data for app
        self.data_directory = Path(os.path.join(self.save_directory, 'UserData/user_data.json')) #Joins to get path to user_data folder for read/writing
        self.history_directory = Path(os.path.join(self.save_directory, 'ComparisonHistory')) #Joins to set default path to read comparison history from if the save location has not been changed

        #Determines if the save directory for history has changes. Creates necessary parent files for default location if not
        if self.data_directory.exists():
            with open(self.data_directory, 'r') as file:
                self.history_directory = Path(json.load(file))
        else:
            self.data_directory.parent.mkdir(parents=True, exist_ok=True) #Call this everytime before this sort of work to avoid issues

            with open(self.data_directory, 'w') as file:
                json.dump(str(self.history_directory), file)

        self.file_id = 1  # Initial file ID to check for existing save documents
        self.history_directory = Path(os.path.join(self.history_directory, f'comparison batch {self.file_id}.txt')) #Joins to get path for initial save name to use
        self.history_directory.parent.mkdir(parents=True, exist_ok=True) #Calls to make sure we can make parent files before all this checking

        # Checks if file for writing comparisons already exists, if it does, it keeps updating to see what number to stick to the end
        while self.history_directory.exists():
            self.file_id += 1
            self.file_path_str = str(self.history_directory).replace(str(self.file_id - 1), str(self.file_id))
            self.history_directory = Path(self.file_path_str)
        """END"""

        self.root.resizable(False, False) #Prevents window from being modified on start

    #Takes two srgb inputs and converts them to L*a*b values and compares (2 - 1)
    def color_compare(self):
        try:
            l1, a1, b1, l2, a2, b2 = calc_lab(self.color_srgb_dictionary[1], self.color_srgb_dictionary[2])
        except (ValueError, TypeError) as e:
            print(f"Data Error: Lacking suitable comparison colors\n1: {self.color_srgb_dictionary[1]}\n2: {self.color_srgb_dictionary[2]}\n{e}")
            return

        # Calculates difference in L*a*b value lengths
        difference = np.sqrt((l2 - l1) ** 2 + (a2 - a1) ** 2 + (b2 - b1) ** 2)

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")  # Saves time data entry created

        # Saves to history and most update recent label
        with open(self.history_directory, 'a') as file:
            file.write(f'Comparison {
            self.comparison_order} | {
            timestamp} | sRGB 1: {
            self.color_srgb_dictionary[1]} | sRGB 2: {
            self.color_srgb_dictionary[2]} | HEX 1: {
            self.color_hex_dictionary[1]} | HEX 2: {
            self.color_hex_dictionary[2]} | L*a*b Difference: ' + str(difference) + '\n')
            self.comparison_order += 1
        self.label.config(text=f"Last Comparison: {np.round(difference, decimals=1)}")

    #Function called when dropdown box selection is made
    def on_selection(self, _=None):
        selected = self.combo.get() #Retrieves the user selection

        #Checks if maximized or windows. Also checks if windows or other stuff. This is the only part of the code I did this for and given my limited code knowledge I bet none fo the path stuff works on the other platforms right. Possibly other things
        if selected == "Maximized":
            self.root.resizable(True, True)

            if platform.system() == "Windows" or platform.system() == "Darwin":
                root.state('zoomed')
            else:  # Linux/Unix
                root.attributes('-zoomed', True)
        elif selected == "Windowed":
            self.root.resizable(True, True)

            if platform.system() == "Windows" or platform.system() == "Darwin":
                root.state('normal')
            else:  # Linux/Unix
                root.attributes('normal', True)

            self.root.geometry(self.init_geometry)
        if selected == "Maximized" or "Windowed":
            self.root.resizable(False, False)
            self.update_font_size()

    #Updates font size on window change
    def update_font_size(self, event=None):
        #Only updates on window changes
        if event and event.widget != self.root:
            return

        #Stores window dims
        base_width = self.init_width
        current_width = self.root.winfo_width()
        scale_factor = (current_width / base_width) ** 0.7

        #Defines new label and button sizes
        label_size = int(10 * scale_factor)
        color_button_size = int(10 * scale_factor)
        srgb_box_size = int(10 * scale_factor)
        hex_box_size = int(10 * scale_factor)
        compare_button_size = int(10 * scale_factor)
        background_button_size = int(7 * scale_factor)
        history_button_size = int(7 * scale_factor)

        #Updates text size
        self.label.configure(font=("Arial", label_size, "bold"))
        self.button_1.configure(font=("Arial", color_button_size))
        self.button_2.configure(font=("Arial", color_button_size))
        self.srgb_box_1.configure(font=("Arial", srgb_box_size))
        self.hex_box_1.configure(font=("Arial", hex_box_size))
        self.srgb_box_2.configure(font=("Arial", srgb_box_size))
        self.hex_box_2.configure(font=("Arial", color_button_size))
        self.background_button.configure(font=("Arial", background_button_size))
        self.button_history_change.configure(font=("Arial", history_button_size))
        self.button_compare.configure(font=("Arial", compare_button_size))

    #Runs when button has been pressed
    def on_button_click(self, button_id="", color_id=None):
        #Disables buttons to avoid having multiple threads of code running using the same variable. Without this destruction and modification of the variable occurs between two separate instances
        if button_id == "gen_color_button":
            if color_id == 1:
                self.button_1.config(state="disabled")
            else:
                self.button_2.config(state="disabled")
        elif button_id == "background_button":
            self.background_button.config(state="disabled")

        #Grabs screenshot at mouse location and color from screenshot
        self.mouse_click_event.clear()
        self.screen_cover() #Brings up gray screen to block user input till mouse clicked

        #Waits for selection from screen_cover to finish. If left click is not used it cancels select
        if self.select_continue:
            x, y = self.last_mouse_pos #Stores last mouse pos for easy calling

            #Suppresses all mouse inputs from other applications so the mouse can be moved out of the way and avoid hover over affects
            listener = mouse.Listener(suppress=True)
            listener.start()

            try:

                #Saves original mouse position then moves mouse out of the way
                original_position = mouse.Controller().position
                mouse.Controller().position = (0, 0)

                #Close overlay and remove the previous overlay designation
                self.overlay.destroy()
                self.overlay = None

                time.sleep(0.1)

                screenshot = ImageGrab.grab(bbox=(x, y, x + 1, y + 1), all_screens=True) #Grab screenshot of pixels about mouse

                mouse.Controller().position = original_position #Reset mouse position

            finally:
                listener.stop() #Stops suppressing regardless of status of try

            if button_id == "gen_color_button":
                #Stores selected color and updates circles
                    self.color_srgb_dictionary[color_id] = screenshot.getpixel((0, 0))

                    r, g, b = self.color_srgb_dictionary[color_id]
                    hex_val = f'#{r:02x}{g:02x}{b:02x}'

                    self.color_hex_dictionary[color_id] = hex_val

                    if color_id == 1:
                        self.hex_box_1.delete(0, tk.END)
                        self.hex_box_1.insert(0, hex_val)
                        self.srgb_box_1.delete(0, tk.END)
                        self.srgb_box_1.insert(0, f"{r}, {g}, {b}")
                        self.circle_canvas_1.set_color(hex_val)
                    elif color_id == 2:
                        self.hex_box_2.delete(0, tk.END)
                        self.hex_box_2.insert(0, hex_val)
                        self.srgb_box_2.delete(0, tk.END)
                        self.srgb_box_2.insert(0, f"{r}, {g}, {b}")
                        self.circle_canvas_2.set_color(hex_val)
            elif button_id == "background_button":
                r, g, b = screenshot.getpixel((0, 0))
                hex_val = f'#{r:02x}{g:02x}{b:02x}'

                #Calculates the optimal text color based on lightness of the selected color
                l = calc_lab([r,g,b])[0]
                if l > 50:
                    label_color = "black"
                else:
                    label_color = "white"

                self.root.configure(bg=hex_val)
                self.circle_canvas_1.configure(bg=hex_val)
                self.circle_canvas_2.configure(bg=hex_val)
                self.label.configure(fg=label_color, bg=hex_val)
                self.col1_frame.configure(bg=hex_val)
                self.col2_frame.configure(bg=hex_val)

        else:
            self.overlay.destroy()
            self.overlay = None

        #Reenables buttons
        if button_id == "gen_color_button":
            if color_id == 1:
                self.button_1.config(state="normal")
            else:
                self.button_2.config(state="normal")
        elif button_id == "background_button":
            self.background_button.config(state="normal")

    #Covers full screens with overlay to block mouse inputs from windows
    def screen_cover(self):
        self.overlay = tk.Toplevel(self.root) #Makes overlay have priority

        #Sets overlay dims
        v_width = self.root.winfo_vrootwidth()
        v_height = self.root.winfo_vrootheight()
        v_x = self.overlay.winfo_vrootx()
        v_y = self.overlay.winfo_vrooty()
        self.overlay.geometry(f"{v_width}x{v_height}+{v_x}+{v_y}") #Adjusts for general windows size to fit multiple monitors

        self.overlay.overrideredirect(True) #Prevents minimize

        #Adjust properties of overlay
        self.overlay.attributes("-alpha", 0.3)
        self.overlay.configure(bg="gray")
        self.overlay.wm_attributes("-topmost", 1)

        #Waits for user to make decision about selecting a new color vs not
        with mouse.Listener(on_click=self.on_mouse_click) as _:
            self.mouse_click_event.wait()

    #On click will select a new color if left click but cancel otherwise. Will delete overlay regardless
    def on_mouse_click(self, x, y, button, pressed):
        #When the mouse is clicked the mouse pos is stored for use after overlay is removed
        if not pressed:
            if button == mouse.Button.left:
                self.select_continue = True
                self.last_mouse_pos = (x, y)
            else:
                self.select_continue = False

            self.mouse_click_event.set()

            return False
        return None

    #Function to run when user presses button to change save location for history files
    def on_history_change(self):
        #Asks for user input on path
        folder_path = filedialog.askdirectory(
            initialdir=str(self.history_directory.parent),
            title="Select a directory to save comparison history in"
        )

        #Runs if path selected, updates path, saves to user_data, checks if any existing saves exist, makes sure parent files can be made before directory has to be used
        if folder_path:
            self.history_directory = folder_path

            #Saves path to user_data
            with open(self.data_directory, 'w') as file:
                json.dump(str(self.history_directory), file)

            self.file_id = 1  # Initial file ID to check path for
            self.history_directory = Path(os.path.join(self.history_directory, f'comparison batch {self.file_id}.txt'))

            #Enables parent folder creation
            self.history_directory.parent.mkdir(parents=True, exist_ok=True)

            # Checks if file for writing comparisons already exists, if it does, it keeps updating to see what number to stick to the end
            while self.history_directory.exists():
                self.file_id += 1
                self.file_path_str = str(self.history_directory).replace(str(self.file_id - 1), str(self.file_id))
                self.history_directory = Path(self.file_path_str)

                if self.file_id > 10000: break

    #Function designed to run when enter is pressed. Currently only setup only for text box class
    def on_enter(self, type_id, color_id):
        #Grabs values based on which box (1 or 2) is being entered
        if color_id == 1:
            srgb_box, hex_box, circle = self.srgb_box_1, self.hex_box_1, self.circle_canvas_1
        elif color_id == 2:
            srgb_box, hex_box, circle = self.srgb_box_2, self.hex_box_2, self.circle_canvas_2
        else:
            raise ValueError(f'color_id "{color_id}" is not supported. Enter 1 or 2')

        #Performs different type of conversion and stores value to different location based on whether this is a "hex" or "srgb" box. Returns an exception in the event a value is not satisfactory
        try:
            if type_id == "srgb":
                content = srgb_box.get().strip() #Removes unused characters at ends of text
                rgb = tuple(map(int, content.replace("(","").replace(")","").split(','))) #Removes characters spacing numbers and adjusts to fit tuple shape

                #Only converts if there are 3 rgb values (red, green, blue)
                if len(rgb) == 3:
                    hex_val = f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}" #Converts to Hex

                    hex_box.delete(0, tk.END) #Removes current hex box value
                    hex_box.insert(0, hex_val) #Sets converted new value

                    circle.set_color(hex_val) #Updates Circle Color

                    # Saves colors to accessible dictionary
                    self.color_hex_dictionary[color_id] = hex_val
                    self.color_srgb_dictionary[color_id] = rgb
            elif type_id == "hex":
                content = hex_box.get().strip() #Removes unused characters at ends of text
                rgb = ImageColor.getcolor(content, "RGB") #Converts from hex to sRGB

                srgb_box.delete(0, tk.END) #Removes current hex box value
                srgb_box.insert(0, f"{rgb[0]}, {rgb[1]}, {rgb[2]}") #Sets converted new value

                circle.set_color(content) #Updates Circle Color

                # Saves colors to accessible dictionary
                self.color_hex_dictionary[color_id] = content
                self.color_srgb_dictionary[color_id] = rgb
            else:
                raise ValueError(f'type_id "{type_id}" is not supported. Enter "srgb" or "hex"')
        except (ValueError, TypeError) as e:
            print(f"Conversion Error: {e}")

#Class for text boxes for srgb or hex values
class ComboBox(ttk.Combobox):

    #Passes arguments on object creation and runs
    def __init__(self, master, row, column, values="", state="readonly",  width=1, px=0, py=0, ipx=0, ipy=0, sticky='ew', **kwargs): #Sticky can be modified with cardinal directions to set centering or blank
        super().__init__(master, values=values, state=state, width=width, **kwargs) #Passes arguments to tk.Entry
        self.grid(row=row, column=column, padx=px, pady=py, ipadx=ipx, ipady=ipy, sticky=sticky) #Align and pad entry
        self.current(0)
        self.bind("<<ComboboxSelected>>", lambda event: app.on_selection(self)) #Binds selecting an item in the box to code to interpret selection

#Class for button to change history directory
class HistoryButton(tk.Button):
    def __init__(self, master, text, row, column, px=0, py=0, width=1, height=1, ipx=0, ipy= 0, sticky="nsew", **kwargs):
        super().__init__(master, text=text, width=width, height=height,
                         command=lambda: threading.Thread(
                             target=app.on_history_change, daemon=True
                         ).start(), **kwargs) #The command to be called when clicked is set to run continuously in a different thread to avoid being having GUI updated while mainthread is busy
        self.grid(row=row, column=column, padx=px, pady=py, ipadx=ipx, ipady=ipy, sticky=sticky)

#Class for button to compare colors
class CompareButton(tk.Button):
    def __init__(self, master, text, row, column, px=0, py=0, width=1, height=1, ipx=0, ipy= 0, sticky="nsew", **kwargs):
        super().__init__(master, text=text, width=width, height=height,
                         command=lambda: threading.Thread(
                             target=app.color_compare, daemon=True
                         ).start(), **kwargs) #The command to be called when clicked is set to run continuously in a different thread to avoid being having GUI updated while mainthread is busy
        self.grid(row=row, column=column, padx=px, pady=py, ipadx=ipx, ipady=ipy, sticky=sticky)

#Class for buttons that prompts the user to pick comparison colors
class ColorButton(tk.Button):
    def __init__(self, master, text, row, column, px=0, py=0, color_id=-1, button_id="", width=1, height=1, ipx=0, ipy= 0, sticky="ew", **kwargs):
        super().__init__(master, text=text, width=width, height=height,
                         command=lambda: threading.Thread(
                             target=app.on_button_click, args=(button_id, color_id,), daemon=True
                         ).start(), **kwargs) #The command to be called when clicked is set to run continuously in a different thread to avoid being having GUI updated while mainthread is busy
        self.grid(row=row, column=column, padx=px, pady=py, ipadx=ipx, ipady=ipy, sticky=sticky)

        if button_id != "background_button" and button_id != "gen_color_button":
            raise ValueError(f'button_id "{button_id}" is not supported. Enter "background_button" or "gen_color_button"')

        if color_id == -1:
            raise ValueError(f'color_id "{color_id}" is not supported. Enter 1 or 2')

#Class for circles to display selected colors. Specifically this is for the canvas which always draws a circle in it
class ColorCircle(tk.Canvas):
    # Passes arguments on object creation and runs
    def __init__(self, master, row, column, px=0, py=0, circle_padding=0, canvas_padding=0, radius=0.5, ipx="0", ipy="0", sticky="nsew", fill="gray", outline="black", circle_border_width=0, canvas_border_width=0, highlight_thickness = 0, **kwargs):

        border = (radius * 2) + canvas_padding #Defines border dimensions of canvas

        super().__init__(master, width=border, height=border, highlightthickness=highlight_thickness, borderwidth=canvas_border_width, **kwargs) #Passes arguments to tk.Canvas
        self.grid(row=row, column=column, padx=px, pady=py, ipadx=ipx, ipady=ipy, sticky=sticky) #Align and pad canvas

        #Defines variables to be passed to draw_circle
        self.circle_padding = circle_padding # Space around circle
        self.circle_color = fill # Circle fill
        self.outline = outline # Circle outline
        self.circle = None # Defines circle such that draw circle def and set_color can access
        self.circle_border_width = circle_border_width #Circle border

        self.bind("<Configure>", self.draw_circle) # Binds changes to window to updating circle by calling draw_circle function

    def draw_circle(self, _=None):
        self.delete("all") # Deletes all of this object

        w = self.winfo_width() #Gets available width
        h = self.winfo_height() #Gets available height

        radius = (min(w, h) //2) - self.circle_padding #Circle radius restricted by smallest dimensions less the padding

        center_x, center_y = w //2, h // 2 #Defines center points of this circle

        #Draws circle
        self.circle = self.create_oval(
            center_x - radius, center_y - radius,
            center_x + radius, center_y + radius,
            fill=self.circle_color, outline=self.outline, width=self.circle_border_width
        )

    #Function that behaves as color property of class
    def set_color(self, hex_color):
        self.circle_color = hex_color
        self.itemconfig(self.circle, fill=hex_color)

#Class for text boxes for srgb or hex values
class TextBox(tk.Entry):
    #Passes arguments on object creation and runs
    def __init__(self, master, row, column, width=1, px=0, py=0, ipx=0, ipy=0, type_id="", color_id=-1, sticky='ew', **kwargs): #Sticky can be modified with cardinal directions to set centering or blank
        super().__init__(master, width=width, **kwargs) #Passes arguments to tk.Entry
        self.grid(row=row, column=column, padx=px, pady=py, ipadx=ipx, ipady=ipy, sticky=sticky) #Align and pad entry

        #Changes initial text box instruction text based on whether this is for hex or srgb
        if type_id == "hex":
            self.insert(0, "#_______ enter")
        elif type_id == "srgb":
            self.insert(0, "___,___,___ enter")
        else:
            raise ValueError(f'type_id "{type_id}" is not supported. Enter "hex" or "srgb"')

        if color_id == -1:
            raise ValueError(f'color_id "{color_id}" is not supported. Enter 1 or 2')

        self.bind("<Return>", lambda event: app.on_enter(type_id, color_id)) #Binds enter key to function to update stored values



if __name__ == "__main__":
    root = tk.Tk()
    app = ColorCompareApp(root)
    root.mainloop()

