SCAN_TOPDIRS = ("in_game", "main_menu", "loading_screen")

CODE_EXTS = {".txt", ".gui"}

EXCLUDE_PARTS = {".git", ".claude", ".gui_workspace", "__pycache__",
                 "tools", ".metadata", ".dev-mods"}

# Files that pdx-game writes into the deployed copy of a mod for its live-game bridge.
# The dev tree never has them. A running game stops reloading a bridge file after
# it sees a delete, so pdx-deploy must not delete or overwrite these.
BRIDGE_GUI = "in_game/gui/agent_bridge.gui"
BRIDGE_CMD_GUI = "in_game/gui/agent_bridge_cmd.gui"
BRIDGE_REGISTRY = "in_game/gui/scripted_widgets/agent_bridge.txt"
# A temporary copy of the vanilla lobby file. It exists only during a launch.
BRIDGE_LOBBY_GUI = "in_game/gui/multiplayer_lobby.gui"
# Copies of vanilla window files with an auto-answer hook. A mod that has its own
# copy of one of these files keeps it, and pdx-game does not write it.
BRIDGE_POPUP_GUIS = ("in_game/gui/eventwindow.gui", "in_game/gui/messages.gui")
BRIDGE_FILES = (BRIDGE_GUI, BRIDGE_CMD_GUI, BRIDGE_REGISTRY, BRIDGE_LOBBY_GUI) + BRIDGE_POPUP_GUIS
