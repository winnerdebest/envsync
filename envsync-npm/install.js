#!/usr/bin/env node

const { execSync } = require('child_process');
const which = require('which');

function checkPython() {
  // Try common Python commands in order of preference
  const pythonCommands = ['python3', 'python', 'py'];

  for (const cmd of pythonCommands) {
    try {
      which.sync(cmd);
      // Verify it's Python 3
      try {
        const version = execSync(`${cmd} --version`, { encoding: 'utf8' });
        if (version.includes('Python 3')) {
          return cmd;
        }
      } catch (e) {
        // Can't get version, try next command
      }
    } catch (e) {
      // Command not found, try next
    }
  }

  return null;
}

function installEnvsync() {
  console.log('📦 Setting up envsync...\n');

  const pythonCmd = checkPython();

  if (!pythonCmd) {
    console.error('❌ Error: Python 3 is not installed.\n');
    console.error('Please install Python 3.7 or higher:');
    console.error('  • Official: https://www.python.org/downloads/');
    console.error('  • macOS: brew install python3');
    console.error('  • Ubuntu/Debian: sudo apt install python3 python3-pip');
    console.error('  • Windows: winget install Python.Python.3\n');
    console.error('After installing Python, run: npm install -g envsync');
    process.exit(1);
  }

  console.log(`✓ Found Python: ${pythonCmd}`);

  try {
    console.log('Installing envsync Python package...\n');

    // Install with user flag to avoid permission issues
    execSync(`${pythonCmd} -m pip install --user envsync`, {
      stdio: 'inherit'
    });

    console.log('\n✅ envsync installed successfully!\n');
    console.log('Get started:');
    console.log('  cd your-project');
    console.log('  envsync init\n');
  } catch (error) {
    console.error('\n❌ Failed to install envsync Python package\n');
    console.error('You can try installing it manually:');
    console.error(`  ${pythonCmd} -m pip install envsync\n`);
    console.error('If issues persist, please report at:');
    console.error('  https://github.com/winnerdebest/envsync/issues');
    process.exit(1);
  }
}

installEnvsync();

