// Reads a PowerShell, batch or VBScript text and points out commands that are retired, dangerous or misleading.
// It is a search by text: it does not run the script and cannot prove that it is safe.
const DOCS = "https://learn.microsoft.com/en-us/", SITE = "https://consolaabierta.com/";
const PS7 = DOCS + "powershell/scripting/whats-new/differences-from-windows-powershell", GONE = DOCS + "windows/whats-new/deprecated-features";
// [id, kind, pattern, Spanish, English, source, guide]. kind: broken (will fail), risk, change (alters the server), check.
const RULES = [
  ["wmic", "broken", /(?<![\w.-])wmic(?:\.exe)?(?=\s)/i, "WMIC ya no está en las versiones nuevas de Windows. Usa Get-CimInstance.", "WMIC is gone from new Windows versions. Use Get-CimInstance.", GONE, "vb"],
  ["wmi-cmdlets", "broken", /\b(?:Get-WmiObject|gwmi|Invoke-WmiMethod|Set-WmiInstance|Remove-WmiObject|Register-WmiEvent)\b/i, "No es de PowerShell 7. A veces responde por una sesión oculta de la 5.1, y el resultado llega sin métodos. Usa Get-CimInstance o Invoke-CimMethod.", "Not part of PowerShell 7. It sometimes answers through a hidden 5.1 session, and the result arrives without methods. Use Get-CimInstance or Invoke-CimMethod.", PS7, "ps"],
  ["vbscript", "broken", /\b(?:cscript|wscript)(?:\.exe)?\b|\.vbs\b|WScript\.CreateObject|CreateObject\s*\(/i, "Depende de VBScript, que Microsoft retira por fases. Pásalo a PowerShell.", "It depends on VBScript, which Microsoft is retiring in phases. Move it to PowerShell.", GONE, "vb"],
  ["eventlog", "broken", /\b(?:Get|Write|New|Clear|Limit|Remove|Show)-EventLog\b|\bNew-WebServiceProxy\b/i, "No es de PowerShell 7: depende de que siga la 5.1. Para leer, usa Get-WinEvent.", "Not part of PowerShell 7: it depends on 5.1 staying. To read, use Get-WinEvent.", PS7, "ps"],
  ["workflow", "broken", /^\s*workflow\s+[\w-]+|\bRegister-ScheduledJob\b|\bAdd-PSSnapin\b/im, "No existe en PowerShell 7: hay que rehacer esta parte.", "Not in PowerShell 7: this part has to be redone.", PS7, "ps"],
  ["ps2", "broken", /powershell(?:\.exe)?\s+.*-v(?:ersion)?\s+2\b/i, "PowerShell 2.0 está retirado y se salta protecciones de las versiones nuevas.", "PowerShell 2.0 is retired and bypasses protections of newer versions.", GONE],
  ["msonline", "broken", /\bConnect-MsolService\b|\b(?:Get|Set|New|Remove)-Msol\w+|\bConnect-AzureAD\b|\b(?:Get|Set|New|Remove|Add)-AzureAD\w+/i, "Microsoft ha dejado atrás los módulos MSOnline y AzureAD. Usa Microsoft Graph PowerShell.", "Microsoft has deprecated the MSOnline and AzureAD modules. Use Microsoft Graph PowerShell.", DOCS + "powershell/microsoftgraph/migration-steps"],
  ["ews", "broken", /EWS\/Exchange\.asmx|Microsoft\.Exchange\.WebServices/i, "EWS se apaga en Exchange Online el 1 de abril de 2027.", "EWS switches off in Exchange Online on 1 April 2027.", "https://techcommunity.microsoft.com/blog/exchange/exchange-online-ews-your-time-is-almost-up/4492361", "ews"],
  ["wuauclt", "broken", /\bwuauclt(?:\.exe)?\s+\/(?:detectnow|updatenow)/i, "Esa opción no hace nada en Windows Server 2016 y posteriores, y no avisa.", "That option does nothing on Windows Server 2016 and later, and does not say so.", ""],
  ["at", "broken", /(?:^|\s|&)at(?:\.exe)?\s+\d{1,2}:\d{2}/im, "at.exe se retira. Usa Register-ScheduledTask.", "at.exe is being removed. Use Register-ScheduledTask.", DOCS + "windows-server/get-started/removed-deprecated-features-windows-server"],
  ["run-download", "risk", /(?:iex|Invoke-Expression)\b[^\n]*(?:iwr|irm|Invoke-WebRequest|Invoke-RestMethod|DownloadString)|(?:iwr|irm|Invoke-WebRequest|Invoke-RestMethod|DownloadString)[^\n]*\|\s*(?:iex|Invoke-Expression)\b/i, "Descarga código y lo ejecuta sin que nadie lo lea. Descárgalo, léelo y comprueba su firma o su hash.", "It downloads code and runs it unread. Download it, read it and check its signature or hash.", ""],
  ["iex", "risk", /\b(?:Invoke-Expression|iex)\b/i, "Ejecuta un texto como si fuera código. Si ese texto viene de fuera, puede hacer cualquier cosa.", "It runs text as code. If that text comes from outside, it can do anything.", DOCS + "powershell/scripting/security/preventing-script-injection"],
  ["encoded", "risk", /-e(?:nc|ncodedcommand)?\s+[A-Za-z0-9+/=]{40,}/i, "Lleva una orden codificada: no se ve lo que hace. Descodifícala antes.", "It carries an encoded command: you cannot see what it does. Decode it first.", ""],
  ["password", "risk", /(?:password|passwd|pwd|contrase(?:ñ|n)a|secret|apikey|api_key)\w*\s*=\s*["'][^"'$\s]{4,}["']|ConvertTo-SecureString\s+(?:-String\s+)?["'][^"'$]+["'][^\n]*-AsPlainText|\bnet\s+user\s+\S+\s+\S+\s+\/add/i, "Parece que hay una contraseña escrita en el script. Cámbiala y sácala de ahí.", "There seems to be a password written in the script. Change it and take it out.", ""],
  ["cert", "risk", /-SkipCertificateCheck\b|ServerCertificateValidationCallback\s*=|TrustAllCerts/i, "No comprueba el certificado: cualquiera en medio puede hacerse pasar por el servidor.", "It does not check the certificate: anyone in between can pose as the server.", ""],
  ["old-tls", "risk", /SecurityProtocolType\]?::(?:Ssl3|Tls11|Tls)(?!\d)|SecurityProtocol\s*=\s*['"]?(?:Ssl3|Tls11|Tls)['"]?(?![\d\w])/i, "Pide TLS 1.0, 1.1 o SSL 3, desactivados en las versiones nuevas. Usa Tls12 o no lo fijes.", "It asks for TLS 1.0, 1.1 or SSL 3, disabled in new versions. Use Tls12 or do not set it.", GONE, "tls"],
  ["smb1", "risk", /(?:Enable-WindowsOptionalFeature|Install-WindowsFeature|Add-WindowsFeature)[^\n]*(?:SMB1|FS-SMB1)|EnableSMB1Protocol\s+\$true/i, "Activa SMBv1, un protocolo inseguro que Windows Server 2028 ya no trae.", "It turns on SMBv1, an insecure protocol that Windows Server 2028 no longer has.", DOCS + "windows-server/storage/file-server/troubleshoot/detect-enable-and-disable-smbv1-v2-v3", "smb"],
  ["defences", "risk", /DisableRealtimeMonitoring\s+(?:\$true|1)|advfirewall\s+set\s+\w+\s+state\s+off|Set-NetFirewallProfile[^\n]*-Enabled\s+(?:False|\$false)|EnableLUA[^\n]*\b0\b/i, "Apaga una protección del servidor. Casi siempre basta con una excepción concreta.", "It turns off a protection of the server. A specific exception is almost always enough.", ""],
  ["policy", "risk", /Set-ExecutionPolicy\s+(?:-ExecutionPolicy\s+)?(?:Unrestricted|Bypass)/i, "Deja ejecutar cualquier script en la máquina. Usa RemoteSigned, o solo para ese proceso.", "It lets any script run on the machine. Use RemoteSigned, or only for that process.", DOCS + "powershell/module/microsoft.powershell.core/about/about_execution_policies"],
  ["product", "risk", /\bWin32_Product\b/i, "Consultar Win32_Product comprueba y puede reparar cada programa instalado: es lento y toca el servidor. Lee las claves Uninstall del registro.", "Querying Win32_Product checks and may repair every installed program: it is slow and touches the server. Read the Uninstall registry keys.", ""],
  ["delete-variable", "change", /Remove-Item\b(?=[^\n]*-Recurse)(?=[^\n]*["']?\$[\w:{}.]+["']?\\)/i, "Borra en cadena a partir de una variable. Si está vacía, la ruta empieza en la raíz del disco. Compruébala antes y prueba con -WhatIf.", "It deletes recursively from a variable. If it is empty, the path starts at the root of the drive. Check it first and try -WhatIf.", ""],
  ["delete", "change", /\bRemove-(?!Variable|Module|PSSession|CimSession|Job|Event\b|TypeData|PSDrive)\w+|\b(?:rmdir|rd|del)\s+\/s|\bFormat-Volume\b|\bClear-(?:Disk|Content|RecycleBin)\b|\bUninstall-\w+/i, "Borra o desinstala. Mira qué alcanza y pruébalo antes con -WhatIf.", "It deletes or uninstalls. See what it reaches and try it first with -WhatIf.", ""],
  ["restart", "change", /\b(?:Restart|Stop)-(?:Computer|Service|VM|Cluster\w*)\b|\bshutdown(?:\.exe)?\s+\/[rs]\b|\biisreset\b/i, "Para o reinicia algo. Lánzalo en una ventana.", "It stops or restarts something. Run it in a window.", ""],
  ["set", "change", /\b(?:Set|New|Add|Enable|Disable|Install|Move|Rename)-(?!Variable|Object|Location|Item\b(?=[^\n]*Env:)|TimeSpan|Member|Type\b|StrictMode|PSSession|CimSession|Alias|PSDebug|Guid|PSDrive|TemporaryFile|WebRequest)[A-Z]\w+/, "Cambia la configuración. Apunta el valor de antes para poder volver.", "It changes the configuration. Write down the previous value so you can go back.", ""],
  ["silent", "check", /-(?:ErrorAction|EA)\s+(?:SilentlyContinue|Ignore|0)\b|\$ErrorActionPreference\s*=\s*["']?SilentlyContinue|2>\s*\$null/i, "Calla los errores. Si algo falla, el resultado parecerá correcto o vacío.", "It silences errors. If something fails, the result will look right or empty.", DOCS + "powershell/module/microsoft.powershell.core/about/about_preference_variables"],
  ["empty-catch", "check", /catch\s*(?:\[[^\]]+\]\s*)?\{\s*\}/i, "Un catch vacío esconde el fallo. Escribe al menos el error.", "An empty catch hides the failure. At least write the error.", ""],
  ["mail", "check", /\bSend-MailMessage\b/i, "Microsoft lo da por obsoleto: no garantiza una conexión segura con el servidor de correo.", "Microsoft considers it obsolete: it does not guarantee a secure connection to the mail server.", DOCS + "powershell/module/microsoft.powershell.utility/send-mailmessage"],
];
const GUIDES = { vb: ["es/analisis/vbscript-wmic-powershell/", "en/analysis/vbscript-wmic-powershell/"], ps: ["es/analisis/tareas-programadas-powershell-7/", "en/analysis/scheduled-tasks-powershell-7/"], ews: ["es/analisis/ews-exchange-online-abril-2027/", "en/analysis/ews-exchange-online-april-2027/"], tls: ["es/analisis/auditar-tls-antiguo/", "en/analysis/audit-old-tls/"], smb: ["es/analisis/auditar-smb1-windows-server/", "en/analysis/audit-smb1-windows-server/"] };
const ORDER = { broken: 0, risk: 1, change: 2, check: 3 };

// Blanks the comments and keeps the line numbers.
function withoutComments(text) {
  const keep = (m) => m.replace(/[^\n]/g, " ");
  return text.replace(/<#[\s\S]*?#>/g, keep).split("\n").map((line) => {
    if (/^\s*(?:rem\s|::)/i.test(line)) return "";
    let quote = "";
    for (let i = 0; i < line.length; i++) {
      const c = line[i];
      if (quote) { if (c === quote) quote = ""; } else if (c === '"' || c === "'") { if (c === "'" && !line.slice(0, i).trim()) return ""; quote = c; } else if (c === "#" && (i === 0 || /[\s;(){}]/.test(line[i - 1]))) return line.slice(0, i);
    }
    return line;
  }).join("\n");
}

export function reviewScript(text, language = "en") {
  const es = language === "es", lines = withoutComments(String(text).replace(/\r\n?/g, "\n")).split("\n"), findings = [];
  // Names that the script itself defines are not Windows commands.
  const own = [...lines.join("\n").matchAll(/^\s*function\s+(?:\w+:)?([\w-]+)/gim)].map((m) => m[1].replace(/[^\w-]/g, "")), ownNames = own.length && new RegExp(`\\b(?:${own.join("|")})(?![\\w-])`, "gi");
  if (ownNames) for (const [i, line] of lines.entries()) lines[i] = line.replace(ownNames, "");
  for (const [id, kind, pattern, inSpanish, inEnglish, source, guide] of RULES) {
    const at = lines.flatMap((line, i) => (pattern.test(line) ? [i + 1] : []));
    if (!at.length) continue;
    // The narrower rule already says it.
    if (id === "iex" && findings.some((f) => f.id === "run-download" && at.every((n) => f.lines.includes(n)))) continue;
    if (id === "delete") { const other = findings.find((f) => f.id === "delete-variable"); if (other && at.every((n) => other.lines.includes(n))) continue; }
    findings.push({ id, kind, lines: at.slice(0, 30), count: at.length, text: es ? inSpanish : inEnglish, ...(source && { source }), ...(guide && { guide: SITE + GUIDES[guide][es ? 0 : 1] }) });
  }
  findings.sort((a, b) => ORDER[a.kind] - ORDER[b.kind] || a.lines[0] - b.lines[0]);
  return { lines: lines.length, readOnly: !findings.some((f) => f.kind === "change"), findings };
}
