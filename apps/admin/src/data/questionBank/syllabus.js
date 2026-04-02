export const SYLLABUS = {
  // ========================== 数据结构 (DS) ==========================
  'DS-1-1': { name: '算法复杂度分析', subject: '数据结构' },
  'DS-2-1': { name: '线性表的顺序存储结构', subject: '数据结构' },
  'DS-2-2': { name: '线性表的链式存储结构', subject: '数据结构' },
  'DS-3-1': { name: '栈与队列的定义、性质与基本操作', subject: '数据结构' },
  'DS-3-2': { name: '栈的应用：括号匹配与表达式求值', subject: '数据结构' },
  'DS-3-3': { name: '数组与特殊矩阵的压缩存储', subject: '数据结构' },
  'DS-4-1': { name: '树与二叉树的定义、性质与存储', subject: '数据结构' },
  'DS-4-2': { name: '二叉树遍历与遍历序列应用', subject: '数据结构' },
  'DS-4-3': { name: '树、森林与二叉树的转换及遍历', subject: '数据结构' },
  'DS-4-4': { name: '线索二叉树、哈夫曼树与并查集', subject: '数据结构' },
  'DS-5-1': { name: '图的基本概念与存储结构', subject: '数据结构' },
  'DS-5-2': { name: '图的遍历：DFS / BFS', subject: '数据结构' },
  'DS-5-3': { name: '最小生成树：Prim / Kruskal', subject: '数据结构' },
  'DS-5-4': { name: '最短路径：Dijkstra / Floyd', subject: '数据结构' },
  'DS-5-5': { name: '图的应用：拓扑排序与关键路径', subject: '数据结构' },
  'DS-6-1': { name: '顺序查找与折半查找', subject: '数据结构' },
  'DS-6-2': { name: '树型查找：BST / AVL / B 树', subject: '数据结构' },
  'DS-6-3': { name: '散列表与哈希冲突处理', subject: '数据结构' },
  'DS-7-1': { name: '插入排序与交换排序', subject: '数据结构' },
  'DS-7-2': { name: '选择排序、归并排序与基数排序', subject: '数据结构' },

  // ========================== 计算机组成原理 (CO) ==========================
  'CO-1-1': { name: '计算机系统层次结构与性能指标', subject: '组成原理' },
  'CO-2-1': { name: '数制与编码表示', subject: '组成原理' },
  'CO-2-2': { name: '定点数、浮点数与机器运算', subject: '组成原理' },
  'CO-3-1': { name: '存储器分类、层次与性能指标', subject: '组成原理' },
  'CO-3-2': { name: '主存组织、扩展与地址译码', subject: '组成原理' },
  'CO-3-3': { name: 'Cache 原理与地址映射', subject: '组成原理' },
  'CO-3-4': { name: '虚拟存储器', subject: '组成原理' },
  'CO-4-1': { name: '指令格式与寻址方式', subject: '组成原理' },
  'CO-5-1': { name: 'CPU 控制器：硬布线与微程序', subject: '组成原理' },
  'CO-5-2': { name: '指令流水线与性能分析', subject: '组成原理' },
  'CO-5-3': { name: '多处理器与向量处理基础', subject: '组成原理' },
  'CO-6-1': { name: '总线标准与仲裁', subject: '组成原理' },
  'CO-7-1': { name: 'I/O 接口、中断与中断系统', subject: '组成原理' },
  'CO-7-2': { name: 'DMA 与通道方式', subject: '组成原理' },

  // ========================== 操作系统 (OS) ==========================
  'OS-1-1': { name: '操作系统特征、引导与系统调用', subject: '操作系统' },
  'OS-2-1': { name: '进程状态切换与 PCB', subject: '操作系统' },
  'OS-2-2': { name: '线程模型', subject: '操作系统' },
  'OS-2-3': { name: '处理机调度算法', subject: '操作系统' },
  'OS-2-4': { name: '进程同步与互斥：信号量 / PV', subject: '操作系统' },
  'OS-2-5': { name: '死锁判定、避免与解除', subject: '操作系统' },
  'OS-3-1': { name: '内存分配与非连续存储管理', subject: '操作系统' },
  'OS-3-2': { name: '请求分页与页面置换算法', subject: '操作系统' },
  'OS-4-1': { name: '文件系统结构与目录管理', subject: '操作系统' },
  'OS-4-2': { name: '文件实现、磁盘结构与调度', subject: '操作系统' },
  'OS-5-1': { name: 'I/O 核心子系统与 SPOOLing', subject: '操作系统' },

  // ========================== 计算机网络 (CN) ==========================
  'CN-1-1': { name: 'OSI / TCP-IP 体系结构与性能指标', subject: '计算机网络' },
  'CN-2-1': { name: '物理层传输介质与典型设备', subject: '计算机网络' },
  'CN-3-1': { name: '流量控制、差错控制与可靠传输', subject: '计算机网络' },
  'CN-3-2': { name: '介质访问控制：CSMA/CD / CSMA/CA', subject: '计算机网络' },
  'CN-3-3': { name: '以太网交换机与 VLAN', subject: '计算机网络' },
  'CN-4-1': { name: 'IP 地址、子网划分与 CIDR', subject: '计算机网络' },
  'CN-4-2': { name: '路由算法与路由协议', subject: '计算机网络' },
  'CN-4-3': { name: 'ARP、DHCP 与 ICMP', subject: '计算机网络' },
  'CN-5-1': { name: 'UDP、TCP 报文段与首部', subject: '计算机网络' },
  'CN-5-2': { name: 'TCP 流量控制与拥塞控制', subject: '计算机网络' },
  'CN-6-1': { name: '应用层协议：DNS / FTP / HTTP / E-mail', subject: '计算机网络' }
}

const SUBJECT_META = {
  数据结构: {
    key: 'ds',
    chapters: [
      { number: '1', name: '绪论与算法复杂度', shortName: '绪论', focus: '基本概念、抽象数据类型与复杂度分析' },
      { number: '2', name: '线性表', shortName: '线性表', focus: '顺序表、链表与典型线性结构操作' },
      { number: '3', name: '栈、队列与数组', shortName: '栈队列数组', focus: '栈、队列及数组压缩存储等高频题型' },
      { number: '4', name: '树与二叉树', shortName: '树与二叉树', focus: '二叉树遍历、树森林转换与哈夫曼树' },
      { number: '5', name: '图', shortName: '图', focus: '遍历、最小生成树、最短路径与关键路径' },
      { number: '6', name: '查找', shortName: '查找', focus: '顺序查找、折半查找、树表与哈希' },
      { number: '7', name: '排序', shortName: '排序', focus: '插入、交换、选择、归并与基数排序' }
    ]
  },
  组成原理: {
    key: 'co',
    chapters: [
      { number: '1', name: '计算机系统概述', shortName: '系统概述', focus: '层次结构、性能指标与基本组成' },
      { number: '2', name: '数据表示与机器运算', shortName: '数据表示与运算', focus: '数制、编码、定点与浮点运算' },
      { number: '3', name: '存储系统', shortName: '存储系统', focus: '主存、Cache、虚拟存储与层次结构' },
      { number: '4', name: '指令系统', shortName: '指令系统', focus: '指令格式、寻址方式与 CISC / RISC' },
      { number: '5', name: '中央处理器', shortName: '中央处理器', focus: '控制器、流水线与 CPU 工作过程' },
      { number: '6', name: '总线', shortName: '总线', focus: '总线结构、仲裁与数据传输方式' },
      { number: '7', name: '输入 / 输出系统', shortName: 'I/O 系统', focus: '中断、DMA 与 I/O 组织方式' }
    ]
  },
  操作系统: {
    key: 'os',
    chapters: [
      { number: '1', name: '操作系统概述', shortName: '系统概述', focus: '特征、功能、系统调用与系统引导' },
      { number: '2', name: '进程、线程与处理机调度', shortName: '进程与调度', focus: '进程线程、同步互斥、调度与死锁' },
      { number: '3', name: '内存管理', shortName: '内存管理', focus: '连续分配、分页、段页式与页面置换' },
      { number: '4', name: '文件管理', shortName: '文件管理', focus: '文件结构、目录、共享保护与磁盘调度' },
      { number: '5', name: '设备管理与输入 / 输出', shortName: '设备管理', focus: 'I/O 控制、缓冲、设备分配与 SPOOLing' }
    ]
  },
  计算机网络: {
    key: 'cn',
    chapters: [
      { number: '1', name: '网络体系结构与性能指标', shortName: '体系结构', focus: 'OSI、TCP/IP、分层思想与性能指标' },
      { number: '2', name: '物理层', shortName: '物理层', focus: '传输介质、编码与典型物理设备' },
      { number: '3', name: '数据链路层', shortName: '数据链路层', focus: '成帧、可靠传输、介质访问控制与交换' },
      { number: '4', name: '网络层', shortName: '网络层', focus: 'IP、路由、ARP / ICMP / DHCP 等协议' },
      { number: '5', name: '传输层', shortName: '传输层', focus: 'UDP、TCP、流量控制与拥塞控制' },
      { number: '6', name: '应用层', shortName: '应用层', focus: 'DNS、FTP、HTTP 与电子邮件' }
    ]
  }
}

function parsePointId(pointId) {
  const [subjectCode = '', chapterNumber = '', pointNumber = ''] = String(pointId || '').split('-')
  return {
    subjectCode: subjectCode.toUpperCase(),
    chapterNumber,
    pointNumber
  }
}

export function getSyllabusPointName(pointId) {
  return SYLLABUS[pointId]?.name || pointId
}

export function getOrderedPointEntriesBySubject(subjectName) {
  return Object.entries(SYLLABUS)
    .filter(([, point]) => point.subject === subjectName)
    .map(([id, point], index) => {
      const parsed = parsePointId(id)
      const chapterName =
        SUBJECT_META[subjectName]?.chapters.find((chapter) => chapter.number === parsed.chapterNumber)?.name || '未归类章节'

      return {
        id,
        ...point,
        order: index,
        subjectKey: SUBJECT_META[subjectName]?.key || parsed.subjectCode.toLowerCase(),
        chapterNumber: parsed.chapterNumber,
        pointNumber: parsed.pointNumber,
        chapterName,
        displayLabel: `${parsed.chapterNumber}.${parsed.pointNumber} ${point.name}`
      }
    })
}

export function getSyllabusTreeBySubject(subjectName) {
  const meta = SUBJECT_META[subjectName]
  const orderedPoints = getOrderedPointEntriesBySubject(subjectName)
  const chapterMap = new Map(
    (meta?.chapters || []).map((chapter) => [
      chapter.number,
      {
        id: `${meta.key}-chapter-${chapter.number}`,
        name: chapter.name,
        shortName: chapter.shortName || chapter.name,
        displayName: `第${chapter.number}章 ${chapter.name}`,
        focus: chapter.focus || '',
        chapterNumber: chapter.number,
        points: []
      }
    ])
  )

  const fallbackChapter = {
    id: `${meta?.key || 'misc'}-chapter-misc`,
    name: '未归类章节',
    shortName: '未归类章节',
    displayName: '未归类章节',
    focus: '',
    chapterNumber: 'misc',
    points: []
  }

  orderedPoints.forEach((point) => {
    const chapter = chapterMap.get(point.chapterNumber)
    if (chapter) {
      chapter.points.push(point)
      return
    }
    fallbackChapter.points.push(point)
  })

  const chapters = [...chapterMap.values()]
  if (fallbackChapter.points.length > 0) {
    chapters.push(fallbackChapter)
  }

  return {
    subject: subjectName,
    subjectKey: meta?.key || '',
    chapters
  }
}
