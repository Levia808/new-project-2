module.exports = {
  configureWebpack: {
    resolve: {
      alias: {
        vue$: '@vue/compat',
      },
    },
  },
  chainWebpack(config) {
    config.module
      .rule('vue')
      .use('vue-loader')
      .tap(options => ({
        ...options,
        compilerOptions: {
          ...options.compilerOptions,
          compatConfig: { MODE: 2 },
        },
      }));
  },
  pluginOptions: {
    electronBuilder: {
      nodeIntegration: true,
      builderOptions: {
        productName: 'Aria UI Migration Spike',
        directories: { output: 'dist_electron' },
        electronDist: 'node_modules/electron/dist',
        win: { target: ['dir'], signAndEditExecutable: false },
      },
    },
  },
};
