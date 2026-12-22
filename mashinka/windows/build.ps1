# Сборка на Windows: компилятор .NET Framework 4.8 (уже есть в системе) + библиотека WebView2 из NuGet. Всё попадает внутрь одного exe.
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot; $core = Resolve-Path "$here\..\core"; $tmp = "$here\obj"; $ver = '1.0.3240.44'
New-Item -ItemType Directory -Force $tmp, "$here\out" | Out-Null
if (!(Test-Path "$tmp\wv")) { Invoke-WebRequest "https://www.nuget.org/api/v2/package/Microsoft.Web.WebView2/$ver" -OutFile "$tmp\wv.zip"; Expand-Archive "$tmp\wv.zip" "$tmp\wv" }
$lib = "$tmp\wv\lib\net462"
$a = @('/nologo','/target:winexe','/platform:x64','/optimize+','/codepage:65001',"/win32icon:$here\app.ico","/win32manifest:$here\app.manifest","/out:$here\out\PechatnayaMashinka.exe",
  '/r:System.Web.Extensions.dll',"/r:$lib\Microsoft.Web.WebView2.Core.dll","/r:$lib\Microsoft.Web.WebView2.WinForms.dll",
  "/res:$lib\Microsoft.Web.WebView2.Core.dll,lib/Microsoft.Web.WebView2.Core.dll","/res:$lib\Microsoft.Web.WebView2.WinForms.dll,lib/Microsoft.Web.WebView2.WinForms.dll",
  "/res:$tmp\wv\runtimes\win-x64\native\WebView2Loader.dll,app/WebView2Loader.dll")
Get-ChildItem $core -Recurse -File | ForEach-Object { $a += "/res:$($_.FullName),app/$($_.FullName.Substring($core.Path.Length + 1).Replace('\','/'))" }
$a += "$here\Program.cs", "$here\Web.cs"
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" $a
if ($LASTEXITCODE) { throw 'csc' }
Get-Item "$here\out\PechatnayaMashinka.exe"
