# guide-assets

知识点讲解图片静态资源目录。

当前目录用于知识点讲解正文配图。管理端讲解工作台上传图片后，文件会落在这里，并通过 `/guide-assets/...` 提供只读访问。

正式状态说明见：

- [docs/content/知识点讲解录入流程.md](../../docs/content/知识点讲解录入流程.md)

推荐结构：

- `guide-assets/<examCode>/<section>/<kind>/<target>/xxx.png`

例如：

- `guide-assets/408/ds/point/408-DS-1-1/fig1.png`
- `guide-assets/408/os/chapter/chapter-2/overview.png`

在讲解 Markdown 中这样引用：

```md
![配图1](/guide-assets/408/ds/point/408-DS-1-1/fig1.png)
```

