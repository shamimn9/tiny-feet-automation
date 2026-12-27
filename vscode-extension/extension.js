const vscode = require('vscode');
const cp = require('child_process');
const path = require('path');
const fs = require('fs');

function activate(context) {
  const disposable = vscode.commands.registerCommand('viralurdu.openPanel', () => {
    const folder = vscode.workspace.workspaceFolders?.[0];
    if (!folder) { vscode.window.showErrorMessage('Open the ViralUrdu-AI-5v2 project folder first.'); return; }
    const root = folder.uri.fsPath;
    const panel = vscode.window.createWebviewPanel('viralurduPanel', 'ViralUrdu AI', vscode.ViewColumn.One, { enableScripts: true });
    panel.webview.html = getHtml();
    const cfg = vscode.workspace.getConfiguration('viralurdu');
    const conda = cfg.get('condaExecutable', 'conda');
    const env = cfg.get('condaEnvironment', 'viralurdu');
    const cloneEnv = cfg.get('cloneEnvironment', 'viralurdu-clone');
    function run(command, args, label) {
      panel.webview.postMessage({ type: 'status', text: `${label}: starting...` });
      const child = cp.spawn(command, args, { cwd: root, shell: process.platform === 'win32', windowsHide: true });
      child.stdout.on('data', d => panel.webview.postMessage({ type: 'log', text: d.toString() }));
      child.stderr.on('data', d => panel.webview.postMessage({ type: 'log', text: d.toString() }));
      child.on('error', e => panel.webview.postMessage({ type: 'status', text: `Could not start: ${e.message}` }));
      child.on('close', code => panel.webview.postMessage({ type: 'status', text: `${label}: ${code === 0 ? 'completed' : `failed (exit ${code})`}` }));
    }
    panel.webview.onDidReceiveMessage(async msg => {
      if (msg.command === 'generate') {
        run(conda, ['run', '--no-capture-output', '-n', env, 'python', '-m', 'viralurdu.cli', 'run', '--dry-run'], 'Video generation');
      } else if (msg.command === 'discover') {
        run(conda, ['run', '--no-capture-output', '-n', env, 'python', '-m', 'viralurdu.cli', 'discover'], 'Topic discovery');
      } else if (msg.command === 'hardware' || msg.command === 'voice') {
        run(conda, ['run', '--no-capture-output', '-n', env, 'python', '-m', 'viralurdu.cli', msg.command === 'hardware' ? 'hardware' : 'voice-check'], msg.command === 'hardware' ? 'Hardware check' : 'Voice check');
      } else if (msg.command === 'cinematicEnglish') {
        const script = path.join(root, 'content', 'phase6_ai_future.json');
        const out = path.join(root, 'output', 'phase6-ai-future.mp4');
        run(conda, ['run', '--no-capture-output', '-n', cloneEnv, 'python', '-m', 'viralurdu.cinematic', '--script', script, '--out', out, '--voice', 'en-US-GuyNeural', '--rate=-3%', '--auto-footage'], 'Cinematic English video + automatic Pixabay footage');
      } else if (msg.command === 'autoProduce') {
        run(conda, ['run', '--no-capture-output', '-n', cloneEnv, 'python', '-m', 'viralurdu.auto_producer'], 'Phase 7 automatic topic, script and video production');
      } else if (msg.command === 'cloneDemo') {
        const script = path.join(root, 'content', 'ai_jobs_short.json');
        const ref = path.join(root, 'data', 'shamir_voice_reference.wav');
        const out = path.join(root, 'output', 'ai-jobs-with-shamir-voice.mp4');
        run(conda, ['run', '--no-capture-output', '-n', cloneEnv, 'python', '-m', 'voice_clone.render_short', '--script', script, '--reference', ref, '--out', out, '--device', 'cpu'], 'Cloned-voice demo');
      } else if (msg.command === 'scheduleOn' || msg.command === 'scheduleOff') {
        const ps = path.join(root, 'scripts', msg.command === 'scheduleOn' ? 'install_schedule.ps1' : 'remove_schedule.ps1');
        const args = ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ps];
        if (msg.command === 'scheduleOn') args.push(root, env, conda);
        run('powershell.exe', args, msg.command === 'scheduleOn' ? 'Daily schedule setup' : 'Schedule removal');
      } else if (msg.command === 'openOutput') {
        const out = path.join(root, 'output'); fs.mkdirSync(out, { recursive: true });
        cp.spawn('explorer.exe', [out], { detached: true, stdio: 'ignore' }).unref();
      }
    });
  });
  context.subscriptions.push(disposable);
}
function getHtml() {
  return `<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><style>
  body{font-family:var(--vscode-font-family);color:var(--vscode-foreground);padding:22px;max-width:850px;margin:auto}h1{font-size:25px}p,.note{color:var(--vscode-descriptionForeground);line-height:1.55}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px;margin:20px 0}.card{border:1px solid var(--vscode-panel-border);border-radius:9px;padding:14px}button{width:100%;padding:10px;margin:5px 0;background:var(--vscode-button-background);color:var(--vscode-button-foreground);border:0;border-radius:5px;cursor:pointer}button:hover{background:var(--vscode-button-hoverBackground)}#log{white-space:pre-wrap;background:var(--vscode-textCodeBlock-background);padding:12px;border-radius:7px;min-height:130px;max-height:340px;overflow:auto;font-family:var(--vscode-editor-font-family);font-size:12px}.warn{border-left:3px solid var(--vscode-editorWarning-foreground);padding:9px 12px;background:var(--vscode-textBlockQuote-background)}
  </style></head><body><h1>ViralUrdu AI</h1><p>Local video production control panel</p><div class="warn"><b>Important:</b> Generate uses the existing main pipeline and its configured Piper voice. The OmniVoice cloned-voice demo is a separate experimental workflow. Phase 6.1 can automatically download missing scene footage from Pixabay when PIXABAY_API_KEY is configured in .env. Existing clips are kept. Scheduled runs are dry-runs: they do not upload or publish.</div>
  <div class="grid"><div class="card"><h3>Production</h3><button onclick="send('autoProduce')">Phase 7: Generate new trending video</button><button onclick="send('cinematicEnglish')">Generate cinematic English sample (auto footage)</button><button onclick="send('generate')">Generate video</button><button onclick="send('discover')">Discover topics</button><button onclick="send('openOutput')">Open output folder</button></div><div class="card"><h3>System checks</h3><button onclick="send('hardware')">Check hardware</button><button onclick="send('voice')">Check Piper voice</button><button onclick="send('cloneDemo')">Run cloned-voice demo</button></div><div class="card"><h3>Daily automation</h3><p>Automatically discovers a fresh story and renders one video at 10:00 and 18:00. No social publishing. Laptop must be awake and logged in.</p><button onclick="send('scheduleOn')">Enable daily schedule</button><button onclick="send('scheduleOff')">Disable daily schedule</button></div></div><h3>Activity</h3><div id="status">Ready.</div><pre id="log"></pre><script>const vscode=acquireVsCodeApi();function send(command){vscode.postMessage({command})}window.addEventListener('message',e=>{const m=e.data;if(m.type==='status')document.getElementById('status').textContent=m.text;if(m.type==='log'){const el=document.getElementById('log');el.textContent+=m.text;el.scrollTop=el.scrollHeight;}});</script></body></html>`;
}
function deactivate() {}
module.exports = { activate, deactivate };
