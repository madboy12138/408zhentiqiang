# question-assets

题目图片静态资源目录。

正式录题说明见：

- [docs/content/题目录入流程.md](../../docs/content/题目录入流程.md)

当前推荐结构：

- `question-assets/<examCode>/<year>/<questionId>/xxx.png`

例如：

- `question-assets/408/2025/42/fig1.png`
- `question-assets/396/2026/31/stem-1.png`

在题目 Markdown 中这样引用：

```md
![图1](/question-assets/408/2025/42/fig1.png)
```

管理端录题工作台上传题图时，也会按这个目录规则写入仓库。
