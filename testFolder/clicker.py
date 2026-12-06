import customtkinter as ctk


def AppIdenf():
    return True # if hidden from desktop should be False, currently unused

clicks = 0

class App:
    
    AppName = "Кликер"
    appVer = "1.0"

    """для отображения своей иконки обязательно:
    
    icons = {
        "light": icon light,
        "dark": icon dark
    }

    """

    placementCoords = (0, 0) # if needed you can offset
    roost = None

    appFrame = ctk.CTkFrame(roost, width=480, height=640) # main app frame

    def click():
        global clicks
        clicks += 1
        App.testLbl.configure(text=clicks)

    # example ctk stuff
    testLbl = ctk.CTkLabel(appFrame, width=100, height=50, text="0 Clicks")
    testLbl.place(x=480/2, y=640/2)

    button = ctk.CTkButton(appFrame, width=100, height=50, text="Clicks", command=click)
    button.place(x=480/2, y=(640/2)+75)
