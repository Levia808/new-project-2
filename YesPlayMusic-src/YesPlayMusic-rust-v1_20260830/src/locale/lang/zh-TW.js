import zhCN from './zh-CN';

export default {
  ...zhCN,
  library: {
    ...zhCN.library,
    userProfileMenu: {
      ...zhCN.library.userProfileMenu,
      about: '關於',
    },
  },
};
