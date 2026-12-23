const passthrough = text => String(text);

function loadCliColor() {
  try {
    return require('cli-color');
  } catch (error) {
    return {
      blueBright: passthrough,
      redBright: passthrough,
    };
  }
}

module.exports = loadCliColor();
