# 基于用户首次发帖时间的推文爬取方案

## 📋 功能说明

本方案用于：
1. 从超话数据中提取每个用户在超话中的**首次发帖时间**
2. 根据该时间，爬取用户主页在**前后28天**范围内的所有推文

## 📁 文件结构

```
weibospider/
├── spiders/
│   ├── analyze_user_first_post.py      # 分析脚本：提取用户首次发帖时间
│   └── tweet_by_user_first_post.py     # 爬虫：爬取用户指定时间范围的推文
└── run_tweet_by_first_post.py          # 运行脚本：一键执行完整流程
```

## 🚀 使用步骤

### 方法一：一键运行（推荐）

```bash
cd weibospider
python run_tweet_by_first_post.py
```

该脚本会自动执行两个步骤：
1. 分析超话数据，生成用户首次发帖时间映射文件
2. 运行爬虫，爬取每个用户前后28天的推文

### 方法二：分步执行

#### 第一步：分析超话数据

```bash
cd weibospider/spiders
python analyze_user_first_post.py
```

**输入文件**: `output/super_topic_direct_spider_20260527214652.jsonl`  
**输出文件**: `output/user_first_post_in_super_topic.txt`

输出文件格式：
```
user_id	YYYY-MM-DD HH:MM:SS
1654490221	2026-04-27 20:42:42
7558473139	2026-04-26 00:10:01
...
```

#### 第二步：运行爬虫

```bash
cd weibospider
scrapy crawl tweet_spider_by_user_first_post
```

**输入文件**: `output/user_first_post_in_super_topic.txt`  
**输出目录**: `output/user_tweets_by_first_post/`

## ⚙️ 配置参数

### 修改时间范围

在 `tweet_by_user_first_post.py` 中修改：

```python
time_span_days = 28  # 前后各28天，可改为其他值
```

例如，改为前后15天：
```python
time_span_days = 15
```

### 修改输出目录

在 `tweet_by_user_first_post.py` 中修改：

```python
custom_output_dir = '../output/user_tweets_by_first_post'
```

### 修改超话数据源文件

在 `analyze_user_first_post.py` 中修改：

```python
super_topic_file = os.path.join(project_root, 'output', '你的超话文件.jsonl')
```

## 📊 数据流程

```mermaid
graph LR
    A[超话JSONL文件] --> B[analyze_user_first_post.py]
    B --> C[user_first_post_in_super_topic.txt]
    C --> D[tweet_by_user_first_post.py]
    D --> E[output/user_tweets_by_first_post/]
```

## 🔍 输出数据说明

每条推文包含以下额外字段：
- `user_id`: 用户ID
- `first_post_time`: 该用户在超话中的首次发帖时间（格式：YYYY-MM-DD_HH-MM-SS）

可用于后续分析用户行为模式、内容演变等。

## ⚠️ 注意事项

1. **Cookie配置**: 确保 `weibospider/cookie.txt` 已正确配置
2. **速率限制**: 微博API有频率限制，建议控制并发数
3. **403错误**: 如遇到403错误，可能需要更新Cookie或使用代理
4. **存储空间**: 每个用户可能产生大量数据，注意磁盘空间

## 🛠️ 故障排查

### 问题1：找不到超话数据文件

检查文件路径是否正确：
```python
super_topic_file = os.path.join(project_root, 'output', 'super_topic_direct_spider_20260527214652.jsonl')
```

### 问题2：读取不到用户数据

检查 `user_first_post_in_super_topic.txt` 格式是否为：
```
user_id\tYYYY-MM-DD HH:MM:SS
```

### 问题3：爬虫无响应

1. 检查Cookie是否有效
2. 检查网络连接
3. 查看日志中的错误信息

## 📝 示例输出

```
统计信息:
最早发帖时间: 2026-04-20 16:17:00
最晚发帖时间: 2026-05-27 21:29:38
时间跨度: 37 天

共分析 156 个用户
映射已保存到: output/user_first_post_in_super_topic.txt
```

## 🎯 扩展应用

此方案可扩展为：
- 分析用户在不同时间段的内容变化
- 研究用户参与超话前后的行为差异
- 构建用户画像和行为模型
- 检测异常发帖模式

---

**创建时间**: 2026-05-30  
**作者**: AI Assistant
