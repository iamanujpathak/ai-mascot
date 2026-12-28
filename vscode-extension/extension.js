"use strict";

// All this does is call the companion or send it away. What Copilot does, the hooks in ./copilot tell it.
const { spawn } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");
const vscode = require("vscode");

const OFF = path.join(os.homedir(), ".busy-spark", "off");

function run(context, ...args) {
  const packed = path.join(context.extensionPath, "copilot", "companion");
  // Run from the repository, it is beside this folder.
  const cwd = fs.existsSync(packed) ? packed : path.join(context.extensionPath, "..", "companion");
  const python = vscode.workspace.getConfiguration("busySpark").get("python") || "pythonw";
  const child = spawn(python, ["-B", "-m", "busy_spark", ...args], { cwd: os.homedir(), env: { ...process.env, PYTHONPATH: cwd }, detached: true, stdio: "ignore", windowsHide: true });
  child.on("error", () => {
    vscode.window.showWarningMessage(`Busy Spark needs Python 3.10 or newer, and "${python}" was not found. You can name another one in the settings: busySpark.python.`);
  });
  child.unref();
}

function activate(context) {
  const onlyWindows = () => vscode.window.showInformationMessage("Busy Spark shows its mascots over Copilot on Windows only so far.");
  const isWindows = process.platform === "win32";
  context.subscriptions.push(
    vscode.commands.registerCommand("busySpark.come", () => {
      if (!isWindows) return onlyWindows();
      fs.rmSync(OFF, { force: true });
      run(context);
    }),
    vscode.commands.registerCommand("busySpark.go", () => {
      fs.mkdirSync(path.dirname(OFF), { recursive: true });
      fs.writeFileSync(OFF, "");
      run(context, "--stop");
    })
  );
  // Without hooks the mascots would only ever stand there, and nobody would know why.
  const areHooksOff = vscode.workspace.getConfiguration("chat").get("useHooks") === false;
  if (isWindows && areHooksOff && !context.globalState.get("saidHooksAreOff")) {
    context.globalState.update("saidHooksAreOff", true);
    vscode.window.showWarningMessage("Busy Spark cannot see what Copilot does while hooks are turned off.", "Open the Setting").then((picked) => {
      if (picked) vscode.commands.executeCommand("workbench.action.openSettings", "chat.useHooks");
    });
  }
  const isAsked = vscode.workspace.getConfiguration("busySpark").get("startWithEditor");
  if (isWindows && isAsked && !fs.existsSync(OFF)) run(context);
}

module.exports = { activate, deactivate() {} };
