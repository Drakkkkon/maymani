// Сборка Windows-версии: node build.js <electron-win32-x64.zip> <папка вывода>
// Нужны: npm i @electron/asar resedit ; unzip ; makensis
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const asar = require('@electron/asar');
const [zip, out] = process.argv.slice(2).map((p) => path.resolve(p));
const here = __dirname;
const VERSION = require('./app/package.json').version;
(async () => {
  const ResEdit = await import(require('url').pathToFileURL(require.resolve('resedit')).href);
  const dir = path.join(out, 'app-win');
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  execFileSync('unzip', ['-q', zip, '-d', dir]);
  for (const f of fs.readdirSync(path.join(dir, 'locales'))) if (!/^(ru|en-US)\.pak$/.test(f)) fs.rmSync(path.join(dir, 'locales', f));
  fs.rmSync(path.join(dir, 'resources', 'default_app.asar'));
  fs.copyFileSync(path.join(here, '..', 'js', 'data.js'), path.join(here, 'app', 'assets', 'data.js'));
  await asar.createPackage(path.join(here, 'app'), path.join(dir, 'resources', 'app.asar'));
  // имя, значок и сведения о версии в самом exe
  const exe = path.join(dir, 'Moe_Sayty.exe');
  fs.renameSync(path.join(dir, 'electron.exe'), exe);
  const bin = ResEdit.NtExecutable.from(fs.readFileSync(exe), { ignoreCert: true });
  const res = ResEdit.NtExecutableResource.from(bin);
  const icon = ResEdit.Data.IconFile.from(fs.readFileSync(path.join(here, 'app', 'assets', 'icon.ico')));
  for (const g of ResEdit.Resource.IconGroupEntry.fromEntries(res.entries))
    ResEdit.Resource.IconGroupEntry.replaceIconsForResource(res.entries, g.id, g.lang, icon.icons.map((i) => i.data));
  const vi = ResEdit.Resource.VersionInfo.fromEntries(res.entries)[0];
  const lang = vi.getAllLanguagesForStringValues()[0];
  const [a, b, c] = VERSION.split('.').map(Number);
  vi.setFileVersion(a, b, c, 0, lang.lang);
  vi.setProductVersion(a, b, c, 0, lang.lang);
  vi.setStringValues(lang, { ProductName: 'Мое_Сайты', FileDescription: 'Мое_Сайты', CompanyName: 'Drakkkkon', LegalCopyright: 'Drakkkkon', OriginalFilename: 'Moe_Sayty.exe', InternalName: 'Moe_Sayty' });
  vi.outputToResourceEntries(res.entries);
  res.outputResource(bin);
  fs.writeFileSync(exe, Buffer.from(bin.generate()));
  const setup = path.join(out, 'Moe_Sayty_Setup_' + VERSION + '.exe');
  execFileSync('makensis', ['-V2', '-INPUTCHARSET', 'UTF8', '-DVERSION=' + VERSION, '-DSRC=' + dir, '-DOUT=' + setup,
    '-DICON=' + path.join(here, 'app', 'assets', 'icon.ico'), path.join(here, 'installer', 'setup.nsi')], { stdio: 'inherit' });
  console.log(setup, fs.statSync(setup).size);
})().catch((e) => { console.error(e); process.exit(1); });
