# From a chat request to a reusable tool

Choose Gizmo for a reusable node or Plugin for a menu command that builds a chain. A recipe supports 1 to 8 single-input Grade, Blur, Transform or NoOp nodes. Adjustable numeric settings are Grade gamma (0.01 to 10), Blur size (0 to 500) and Transform rotate (-360 to 360). Give the tool a short name starting with a capital letter. Use only letters, digits and underscores.

1. Ask for a tool in Chat. Check the proposed node order. The Review tab shows the generated source.
2. Click the save button in Chat, inspect details and choose an empty destination outside your startup folders. A new subfolder is created. Rename the next version or pick another destination to keep both.
3. Review the exported file before using it. Test in a disposable Nuke session with a simple input image. No automatic installation or execution takes place.

## Try a Gizmo

A tool called SoftPlate produces SoftPlate/SoftPlate.gizmo. In a test Nuke session use the Script Editor with your actual folder path.

    import nuke
    nuke.pluginAddPath("C:/MyTools/SoftPlate")
    nuke.createNode("SoftPlate")

Check the controls and compare the result to the equivalent node chain. Keep the definition available to anyone opening a saved comp that uses it. See [Foundry's Gizmo guide](https://learn.foundry.com/nuke/current/content/comp_environment/configuring_nuke/creating_sourcing_gizmos.html).

## Try a menu plugin

A tool called QuickRotate produces QuickRotate/menu.py. Inspect the code first. In a separate test profile, add the reviewed folder to the plugin path in init.py and restart Nuke.

    import nuke
    nuke.pluginAddPath("C:/MyTools/QuickRotate")

Select one node and choose Artist Tools > QuickRotate in the Nuke menu. Confirm the new chain is connected below that node and undo in one step. Remove the test path and restart to disable the plugin. Never overwrite your own menu.py. See [Foundry's menu guide](https://learn.foundry.com/nuke/current/content/comp_environment/configuring_nuke/custom_menus_toolbars.html).

The chat instructions and examples are in nukemcp/agent_prompt.json. They include Foundry reference links. No external documents are downloaded during a conversation.
