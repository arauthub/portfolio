const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

const rootDir = path.join(__dirname, '..');
const distDir = path.join(rootDir, 'dist');

if (!fs.existsSync(distDir)) {
  fs.mkdirSync(distDir, { recursive: true });
}

const manifest = JSON.parse(fs.readFileSync(path.join(rootDir, 'manifest.json'), 'utf8'));
const zipName = `pagesmash-v${manifest.version}.zip`;
const zipPath = path.join(distDir, zipName);
const latestZipPath = path.join(distDir, 'pagesmash.zip');

for (const oldFile of ['gravidrift.zip', `gravidrift-v${manifest.version}.zip`, zipName, 'pagesmash.zip']) {
  const p = path.join(distDir, oldFile);
  if (fs.existsSync(p)) {
    fs.unlinkSync(p);
  }
}

console.log(`Packaging PageSmash v${manifest.version} for Chrome Web Store...`);

// Files and folders to include in production CWS bundle
const includes = [
  'manifest.json',
  'background',
  'content',
  'lib',
  'popup',
  'test-page',
  'assets/icon16.png',
  'assets/icon32.png',
  'assets/icon48.png',
  'assets/icon128.png',
  'PRIVACY_POLICY.md',
  'README.md'
];

try {
  // Use zip command with exclusion filters
  const cmd = `cd "${rootDir}" && zip -r "${zipPath}" ${includes.join(' ')} -x "*.DS_Store" "*__MACOSX*"`;
  execSync(cmd, { stdio: 'inherit' });
  fs.copyFileSync(zipPath, latestZipPath);

  const stats = fs.statSync(zipPath);
  const sizeKB = (stats.size / 1024).toFixed(1);
  console.log(`\n🎉 Production Chrome Web Store Package Created!`);
  console.log(`📦 File: ${zipPath}`);
  console.log(`📊 Size: ${sizeKB} KB`);
  console.log(`✨ Status: Ready to upload to Chrome Web Store Developer Console!`);
} catch (err) {
  console.error('Packaging failed:', err);
  process.exit(1);
}
