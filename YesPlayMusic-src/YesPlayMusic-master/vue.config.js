const path = require('path');
const fs = require('fs');
const packaging = require('./scripts/check-package-inputs.cjs');

// Vue removes its bundle output before Electron Builder hooks run.
if (process.argv.some(arg => ['electron:build', 'build:electron'].includes(arg))) {
  if (process.argv.some(arg => /^--(?:dest|config|prepackaged)(?:[.=]|$)|^-c/.test(arg))) {
    throw new Error('Package configuration and output overrides are not supported.');
  }
  packaging.preflight(__dirname);
  if (fs.existsSync(path.join(__dirname, 'dist_electron'))) {
    throw new Error('Use a fresh packaging project with no prior output.');
  }
}
function resolve(dir) {
  return path.join(__dirname, dir);
}

module.exports = {
  lintOnSave: false,
  // 生产环境打包不输出 map
  productionSourceMap: false,
  devServer: {
    disableHostCheck: true,
    port: process.env.DEV_SERVER_PORT || 8080,
    proxy: {
      '^/api': {
        target: 'http://localhost:3000',
        changeOrigin: true,
        pathRewrite: {
          '^/api': '/',
        },
      },
    },
  },
  pwa: {
    name: 'Aria',
    iconPaths: {
      favicon32: 'img/icons/favicon-32x32.png',
    },
    themeColor: '#ffffff00',
    manifestOptions: {
      background_color: '#335eea',
    },
    // workboxOptions: {
    //   swSrc: "dev/sw.js",
    // },
  },
  pages: {
    index: {
      entry: 'src/main.js',
      template: 'public/index.html',
      filename: 'index.html',
      title: 'Aria',
      chunks: ['main', 'chunk-vendors', 'chunk-common', 'index'],
    },
  },
  chainWebpack(config) {
    if (config.plugins.has('prefetch-index')) {
      config.plugin('prefetch-index').tap(args => {
        const options = args[0];
        options.fileBlacklist = [...(options.fileBlacklist || []), /aria-(now-playing|legacy-player)/];
        return args;
      });
    }
    config.module.rules.delete('svg');
    config.module.rule('svg').exclude.add(resolve('src/assets/icons')).end();
    config.module
      .rule('icons')
      .test(/\.svg$/)
      .include.add(resolve('src/assets/icons'))
      .end()
      .use('svg-sprite-loader')
      .loader('svg-sprite-loader')
      .options({
        symbolId: 'icon-[name]',
      })
      .end();
    config.module
      .rule('napi')
      .test(/\.node$/)
      .use('node-loader')
      .loader('node-loader')
      .end();

    config.module
      .rule('js')
      .test(/\.m?jsx?$/)
      .include.add(resolve('src'))
      .end()
      .use('babel-loader')
      .loader('babel-loader')
      .end();

    config.module
      .rule('webpack4_es_fallback')
      .test(/\.js$/)
      .include.add(/node_modules/)
      .end()
      .use('esbuild-loader')
      .loader('esbuild-loader')
      .options({ target: 'es2015', format: "cjs" })
      .end();

  },
  // 添加插件的配置
  pluginOptions: {
    // electron-builder的配置文件
    electronBuilder: {
      nodeIntegration: false,
      preload: 'src/electron/preload.js',
      customFileProtocol: '/',
      externals: ['@unblockneteasemusic/rust-napi'],
      builderOptions: {
        productName: 'Aria',
        copyright: 'Copyright (c) Aria',
        // compression: "maximum", // 机器好的可以打开，配置压缩，开启后会让 .AppImage 格式的客户端启动缓慢
        asar: false,
        files: packaging.APP_PATTERNS,
        beforePack: packaging.beforePack,
        afterPack: packaging.afterPack,
        publish: null,
        directories: {
          output: 'dist_electron',
        },
        extraResources: [
          {
            from: 'build/netease-url-backend/Netease_url-main',
            to: 'Netease_url-main',
            filter: packaging.BACKEND_PATTERNS,
          },
        ],
        mac: {
          target: [
            {
              target: 'dmg',
              arch: ['x64', 'arm64', 'universal'],
            },
          ],
          artifactName: '${productName}-${os}-${version}-${arch}.${ext}',
          category: 'public.app-category.music',
          darkModeSupport: true,
        },
        win: {
          target: [
            {
              target: 'portable',
              arch: ['x64'],
            },
            {
              target: 'nsis',
              arch: ['x64'],
            },
          ],
          publisherName: 'Aria',
          icon: 'build/icons/icon.ico',
        },
        linux: {
          target: [
            {
              target: 'AppImage',
              arch: ['x64'],
            },
            {
              target: 'tar.gz',
              arch: ['x64', 'arm64'],
            },
            {
              target: 'deb',
              arch: ['x64', 'armv7l', 'arm64'],
            },
            {
              target: 'rpm',
              arch: ['x64'],
            },
            {
              target: 'snap',
              arch: ['x64'],
            },
            {
              target: 'pacman',
              arch: ['x64'],
            },
          ],
          category: 'Music',
          icon: 'build/icons',
        },
        dmg: {
          icon: 'build/icons/icon.icns',
        },
        deb: {
          // Keep electron-builder's runtime dependencies; apt also supplies ffmpeg and ffprobe.
          depends: ['libgtk-3-0', 'libnotify4', 'libnss3', 'libxss1', 'libxtst6', 'xdg-utils', 'libatspi2.0-0', 'libuuid1', 'libsecret-1-0', 'ffmpeg', 'desktop-file-utils'],
        },
        appImage: {
          artifactName: '${productName}-${version}-linux-${arch}.${ext}',
        },
        nsis: {
          artifactName: '${productName}-${version}-windows-${arch}-setup.${ext}',
          oneClick: false,
          perMachine: true,
          allowToChangeInstallationDirectory: true,
          deleteAppDataOnUninstall: false,
        },
      },
      // 主线程的配置文件
      chainWebpackMainProcess: config => {
        config.plugin('define').tap(args => {
          args[0]['IS_ELECTRON'] = true;
          return args;
        });
        config.resolve.alias.set(
          'jsbi',
          path.join(__dirname, 'node_modules/jsbi/dist/jsbi-cjs.js')
        );

        // The main bundle does not inherit Vue CLI's renderer Babel rules.
        config.module
          .rule('webpack4_es_fallback')
          .test(/\.js$/)
          .include.add(resolve('src'))
          .add(/node_modules/)
          .end()
          .use('esbuild-loader')
          .loader('esbuild-loader')
          .options({ target: 'es2015', format: "cjs" })
          .end();
      },
      // 渲染线程的配置文件
      chainWebpackRendererProcess: config => {
        // 渲染线程的一些其他配置
        // Chain webpack config for electron renderer process only
        // The following example will set IS_ELECTRON to true in your app
        config.plugin('define').tap(args => {
          args[0]['IS_ELECTRON'] = true;
          return args;
        });
      },
      // 主入口文件
      // mainProcessFile: 'src/main.js',
      // mainProcessArgs: []
    },
  },
};
