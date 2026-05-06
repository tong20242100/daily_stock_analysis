配置已完成！现在你的项目结构非常健康，既能享受原作者的更新，又能安全地维护自己的定制内容。

  已经完成的操作：
   1. 关联远程仓库：已添加 myfork 远程地址。
   2. 代码云端备份：你的所有自定义修改（美股集成、搜索优化等）已推送到你 GitHub 仓库的 custom/us-stock-enhancements 分支。
   3. 工作区清理：
       * check_config.py 和 list_models.py 已被正式提交到 custom 分支中，不再是未跟踪状态。
       * 目前的开发环境已切换到 custom/us-stock-enhancements 分支。

  之后如何操作（核心指南）：

  1. 日常开发：
  请确保在 custom/us-stock-enhancements 分支下进行。修改完代码后正常提交并推送：

   1 git add .
   2 git commit -m "你的修改说明"
   3 git push myfork custom/us-stock-enhancements

  2. 获取原作者（上游）更新：
  当你想同步原作者的新功能或修复时，执行以下“三部曲”：

    1 # 第一步：同步主分支
    2 git checkout main
    3 git pull origin main
    4
    5 # 第二步：将更新应用到你的分支（推荐用 rebase）
    6 git checkout custom/us-stock-enhancements
    7 git rebase main
    8
    9 # 第三步：解决冲突（如果有的话）并更新你的 fork
   10 # 修完冲突后：git add . && git rebase --continue
   11 git push myfork custom/us-stock-enhancements --force-with-lease

  3. 博主情报追踪模块 (Influencer Intelligence):
  这是专为你定制的模块，用于分析大 V 信号并积累标的情报。

  核心文件：
  - 运行脚本：`scripts/analyze_influencer.py`
  - 设计文档：`docs/influencer_system_design_v2.md`
  - 原始数据：`data/raw/` (建议存放待分析的推文 JSON)
  - 本地缓存：`data/influencer_cache/` (已忽略，不入库)

  常用命令：
  ```bash
  # 运行指定博主的分析 (全量)
  ./venv/bin/python3 scripts/analyze_influencer.py --file data/raw/tweets.json --id trumoo --limit 0

  # 生成去重后的专业统计报告
  ./venv/bin/python3 -c 'from scripts.analyze_influencer import InfluencerAnalyzer; a = InfluencerAnalyzer("trumoo"); print(a.generate_report())'
  ```

  维护要点：
  - A 股过滤：系统会自动忽略 6 位数字代码，专注于全球科技股。
  - Alpha 对标：美股/全球标的统一对标 QQQ。
  - 成果沉淀：分析结果会自动持久化在 `data/influencer_cache/` 中，方便后续进行多博主交叉验证。