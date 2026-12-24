# Сборка на Windows: компилятор .NET Framework 4.8 (есть в системе) и библиотека WebView2 из NuGet. Страница и библиотеки попадают внутрь одного exe.
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot; $rss = Resolve-Path "$here\.."; $tmp = "$here\obj"; $ver = '1.0.3240.44'
New-Item -ItemType Directory -Force $tmp, "$here\out" | Out-Null
if (!(Test-Path "$tmp\wv")) { Invoke-WebRequest "https://www.nuget.org/api/v2/package/Microsoft.Web.WebView2/$ver" -OutFile "$tmp\wv.zip"; Expand-Archive "$tmp\wv.zip" "$tmp\wv" }
$lib = "$tmp\wv\lib\net462"
$a = @('/nologo','/target:winexe','/platform:x64','/optimize+','/codepage:65001',"/win32icon:$here\app.ico","/win32manifest:$here\app.manifest","/out:$here\out\MoeLenta.exe",
  '/r:System.Web.Extensions.dll','/r:System.Web.dll',"/r:$lib\Microsoft.Web.WebView2.Core.dll","/r:$lib\Microsoft.Web.WebView2.WinForms.dll",
  "/res:$lib\Microsoft.Web.WebView2.Core.dll,lib/Microsoft.Web.WebView2.Core.dll","/res:$lib\Microsoft.Web.WebView2.WinForms.dll,lib/Microsoft.Web.WebView2.WinForms.dll",
  "/res:$tmp\wv\runtimes\win-x64\native\WebView2Loader.dll,app/WebView2Loader.dll")
$skip = '\\windows\\|\\sw\.js$|\\README\.txt$|\\update.*\.json$|icon-(192|512)\.png$|webmanifest$'
Get-ChildItem $rss -Recurse -File | Where-Object { $_.FullName -notmatch $skip } | ForEach-Object { $a += "/res:$($_.FullName),app/$($_.FullName.Substring($rss.Path.Length + 1).Replace('\','/'))" }
$a += "$here\Program.cs", "$here\Net.cs", "$here\MainWindow.cs"
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" $a
if ($LASTEXITCODE) { throw 'csc' }
Get-Item "$here\out\MoeLenta.exe"
