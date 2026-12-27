<p align="center">
  <img src="docs/assets/nukemcp.svg" width="128" height="128" alt="NukeMCP plugin icon">
</p>

# NukeMCP

NukeMCP connects AI assistants to the composition you have open in Foundry Nuke, NukeX or Nuke Studio. Ask an assistant to inspect your node graph, create a grading chain, or turn a useful setup into a reusable tool.

**Auto creates nodes immediately for recognized commands you type.** Choose Explain for advice only. NukeMCP runs on your workstation. You do not need to rent a server. Your AI provider may charge for its services.

## Choose how to work

| I want to... | Where to start |
| --- | --- |
| Use Codex, Claude Code, Claude Desktop, Antigravity, Gemini CLI or OpenCode | Open **MCP** in Nuke and add the app you use. Sign in to that app as usual. |
| Ask questions or build nodes without leaving Nuke | Open **Settings**, choose a provider and use **Chat**. |
| Find a previous draft or review a change | Open **History** or **Review**. |
| Inspect nodes without an AI account | Click **Nodes** or **Selection** in Chat. |

You can use either workflow independently. The MCP connection lets another app call tools in Nuke. Chat has its own provider settings.

## Install on Windows

1. Close Nuke and your AI apps. Install [Python for Windows](https://www.python.org/downloads/windows/) version 3.11 or newer with the `python` command available. This is separate from Nuke's built-in Python.
2. Download **NukeMCP-Windows.zip** from [Releases](https://github.com/dukbyte/NukeMCP/releases). Extract the entire ZIP into a new folder outside your .nuke directory. For an unreleased build see [Builds](#builds).
3. Double-click **Install NukeMCP.cmd** and confirm. It downloads the local server dependencies, installs the plugin in your user profile and backs up a previous standard installation.
4. **First install only** -- open `%USERPROFILE%\.nuke\init.py` in a text editor. Create the file if missing. Back it up and add the following lines once. Leave your other plugins and menu.py in place.

```python
import nuke
nuke.pluginAddPath("./NukeMCP")
```

5. Restart Nuke. Look for **NukeMCP** in the left Nodes toolbar. Open Settings and scroll to the bottom to check **Roto tools r6**.

Already installed in the default folder? Repeat steps 1 to 3 and restart. If your studio manages startup scripts or uses a custom path, check with your pipeline team before installing a second copy.

### Plugin only, macOS or Linux

Extract **NukeMCP.zip** into your home .nuke folder. Check that `~/.nuke/NukeMCP/menu.py` exists. Add the same two lines above and restart. This installs the in-Nuke interface. For external apps also install the server using the [platform guide](docs/MCP_SETUP.md).

## Connect your first app

1. Open a test comp. Choose **NukeMCP > MCP** from the toolbar.
2. Click **Enable connection** if shown. This stores a local connection key securely.
3. Choose **Add an agent...** and pick Codex or another app. Repeat only for the apps you want to see.
4. Close the chosen app before pressing **Install** on its card. This adds the NukeMCP entry to that app's configuration. If the configuration already matches, skip Install.
5. Select **Test connection**. A successful check means the server could read your comp. Restart the app and open a local conversation on the same machine.

Try this in the external app.

> Use nukemcp to list my nodes and tell me which ones are selected. Do not change anything.

Then try a change.

> Create a disconnected Blur and wait for my approval.

In Nuke open **Review**, click **Review next edit**, and check the proposed change. Reject it or approve it once. Ask the assistant to list the nodes again.

**Start Server** runs a separate check inside the panel. Your AI apps start their own servers. You can leave the panel check stopped. **Hide this agent** only hides a card. To disconnect an app, close it and use **More options > Remove config**.

## Rotoscope an outline with MCP

Select a source node in Nuke and ask your external assistant to check for Mocha Pro. Try a small test on a plate at least 400 pixels wide and tall.

> Use NukeMCP to roto the selected image on the current frame. Check Mocha Pro first. Draw a mask named Sign through (100,100), (400,100), (400,300), (100,300) in image pixels. Use native Roto if Mocha is unavailable.

Open **Review > Review next edit**. Check the method, frame and points. With a recognized Mocha Pro plugin, approve the node and copy the prepared contour. Launch Mocha, select the matching frame, paste into **View > Python Script Editor**, review, run and save. With native Nuke, approval draws the editable shape directly.

For an irregular outline, give the assistant guide points and ask it to snap to a nearby edge on a specific channel. This creates an initial outline. It doesn't automatically segment an object or track motion. [See roto options and limits](docs/MCP_SETUP.md#roto-outlines).

## Change several things at once

> Use graph_apply_edits to connect Read1 to Blur1 input 0 and set Blur1 size to 12. Verify both changes.

Replace these names with existing nodes in your comp. A batch of up to 16 connections, disconnections, knob changes, moves and labels has one approval and one Undo group. If an app submits individual requests, use **Review next edit** for each request. Recheck the graph after any error and undo partial work before retrying.

For hands-free routine changes, open **Review**, select **Auto-accept edits** and confirm once. It applies to new node edits from Chat and all authenticated agents across scripts in this Nuke session. Finish any pending reviews first. Click **Turn off auto-accept** above any tab to stop. It resets when you quit Nuke. Save, delete, grouping, viewer capture and file exports still require a decision. Your external app may also ask for permission.

## Make something in Chat

In **Chat > Auto**, try "Create a Blur with size 12" or "Add a Grade and a Blur after the selected node". These direct commands work locally even without a provider. They add nodes immediately in a single Undo group. Use "Set its size to 20" after creating one Blur to target it. Edits to existing nodes still use your approval settings. Reopening a saved conversation does not run the commands again.

For other requests, select **Settings > Provider**. Choose a connection or local model, then save. Some providers require an API key or a separate app. Claude browser mode uses manual copy and paste. See [provider choices](docs/AI_PROVIDERS.md).

In **Chat**, choose a task and describe your idea. Press Enter to send or Shift+Enter for a new line.

| Task | Example |
| --- | --- |
| Auto | Add a Grade after Read1. |
| Explain | How do I soften a matte without shifting its edges? |
| Nodes | Create a Blur with size 12. |
| Gizmo | Make a SoftPlate Gizmo with Grade gamma 1.1 followed by Blur size 4. |
| Plugin | Create a menu tool named QuickRotate that rotates the selected image by 15 degrees. |

For provider proposals awaiting approval, click **Review edit**. If you only receive a text reply, no edit was applied. For a Gizmo or menu plugin, open **Review** to inspect the file, then return to Chat and click **Save Gizmo** or **Save Plugin**. Choose a parent folder. Each export creates a new folder and leaves existing files untouched.

These tools support short chains of Grade, Blur, Transform and NoOp nodes. The assistant supplies a recipe. NukeMCP checks the settings and builds the file locally. Exporting does not install or run it. See [how to test an exported tool](docs/ARTIST_TOOLS.md).

**Nodes** and **Selection** read the graph locally. Turn on **Share selection** only if you want your provider to receive the selected node names and types. History saves conversations locally. Keep credentials and confidential footage details out of prompts.

## Need help?

- [MCP controls](docs/MCP_INTEGRATIONS.md) and [checks for each app](docs/MCP_SETUP.md)
- [OpenCode](docs/OPENCODE_SETUP.md) and [connection problems](docs/TROUBLESHOOTING.md)
- [Window and toolbar](docs/NUKE_WINDOW.md), [authentication](docs/AUTHENTICATION.md) and [privacy](docs/SECURITY.md)
- [Architecture](docs/ARCHITECTURE.md) and [remaining work](docs/ROADMAP.md)

## Builds

Tagged releases include both ZIPs on [GitHub Releases](https://github.com/dukbyte/NukeMCP/releases). If you don't see a release yet, use the latest successful build below. Maintainers can [publish a version tag](docs/DEVELOPMENT.md#automation).

On GitHub, open **Actions > Build NukeMCP**, select a successful run and download **NukeMCP-packages**. Extract that download to get both ZIPs. A GitHub account may be required. To build locally run `python build_plugin.py` in a repository checkout.

## Contributing

Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request. Include your OS, Nuke version, expected behavior and steps to reproduce. Remove private paths, keys and project data.

## License and affiliation

No license has been selected yet. All rights are reserved by the copyright holder. Do not assume permission to redistribute or reuse this code.

NukeMCP is an independent community project. Foundry and Nuke are trademarks of their respective owners.
