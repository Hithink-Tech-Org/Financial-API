# 发布 DSH 插件

插件通过 `dsh-finance-ci.yml` 验包，由 `dsh-finance-release.yml` 发布。两条流程使用 `dsh-plugins/hithink-finance/` 作为 npm 项目根。插件标签格式为 `dsh-finance-vX.Y.Z`，版本取自插件的 `package.json`。

## 准备候选版本

插件 `0.1.5` 内置 CLI `0.2.12` 及同版 Skills。验收覆盖 DSH `0.3.0-rc.2` 和 `0.2.0-rc.2`。`engines.dsh` 和两个 DSH SDK peer 范围显式包含 `^0.3.0-rc.2`。

1. 在插件的 `devDependencies` 中指定已发布 CLI 的精确版本，核对锁文件。构建脚本从该版本提取运行文件、许可证和 Skills 到 `dist/cli/`。插件的 `dependencies` 与 CLI 的运行依赖保持一致，由安装端按平台选择原生模块。构建会检查两份声明，依赖有变化时同步更新并刷新锁文件。

   ```sh
   cd dsh-plugins/hithink-finance
   npm install --save-dev --save-exact @hithink-tech/hithink-finance-cli@0.2.12 --ignore-scripts
   npm ci --ignore-scripts
   npm test
   npm run verify:release-package -- ./out/dsh-finance-release
   ```

2. 在适用的 DSH Web 和 Desktop 验证安装及受影响的功能。CI 隔离安装 tarball，检查内置 CLI 版本、离线命令、Host 入口、工具和 Skill 注册、静态样例、客户端包及许可证。使用 pnpm 默认脚本审批策略验证全新安装、旧版升级及其他插件的增删。已有独立 CLI 时核对其版本保持不变，插件对话和工作台均使用内置版本。
3. 公开候选提交合入 `main` 后，等待该提交的 DSH CI 推送运行成功，并确认运行已上传 `dsh-finance-release-<SHA>-<attempt>`。该制品包含经过安装验证的 tarball 及校验记录。

## 发布和恢复

在 npm 为 `@hithink-tech/dsh-finance` 配置允许 `npm publish` 的 GitHub Actions Trusted Publisher。GitHub 仓库为 `Hithink-Tech-Org/Financial-API`，工作流为 `dsh-finance-release.yml`，环境为 `npm-production`。确认该环境允许对应插件标签部署。新建的绑定须在 2 天内完成首次成功 OIDC 发布。若已过期，在下一次经授权的发布前删除并重新创建绑定。 [npm Trusted Publisher 到期规则](https://docs.npmjs.com/trusted-publishers/#trusted-publisher-configuration-expiry)

得到授权后，为已通过验收的同一提交创建并推送插件标签。发布工作流校验标签版本及 main 推送运行身份，下载并验证该次运行的 tarball，再通过 OIDC 将原文件发布到 npm。稳定版进入插件 npm 包的 `latest`，预发布版进入 `next`。独立 GitHub Release 使用 `--latest=false` 并附上同一个安装包。

GitHub 制品有效期请求为 14 天。缺失或过期时，运行日志会显示对应的 main CI 运行号。重跑该运行的全部任务后，在原插件标签上重新运行发布工作流。恢复时，npm 版本的完整性须与制品一致。GitHub Release 已有同名附件时会逐字节核对。若上次运行中断，重试前也应核对同一标签的未发布草稿和其中的附件。 [重跑 GitHub Actions](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)

最后读回 npm 版本和 dist-tag、GitHub Release 与附件校验值，并使用已发布的版本完成一次隔离安装。
