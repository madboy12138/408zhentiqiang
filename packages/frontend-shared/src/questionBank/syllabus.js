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
  'CN-6-1': { name: '应用层协议：DNS / FTP / HTTP / E-mail', subject: '计算机网络' },

  // ========================== 数学基础 (MATH) ==========================
  'MATH-1-1': { name: '函数值与代入计算', subject: '数学基础' },
  'MATH-1-2': { name: '等差数列基本公式', subject: '数学基础' },
  'MATH-1-3': { name: '极限、连续与导数综合', subject: '数学基础' },
  'MATH-1-4': { name: '积分与几何应用', subject: '数学基础' },
  'MATH-1-5': { name: '多元函数与微分综合', subject: '数学基础' },
  'MATH-1-6': { name: '函数图像与性质分析', subject: '数学基础' },
  'MATH-2-1': { name: '古典概率基础', subject: '数学基础' },
  'MATH-2-2': { name: '矩阵、向量与线性代数综合', subject: '数学基础' },
  'MATH-2-3': { name: '概率统计与随机变量综合', subject: '数学基础' },
  'MATH-3-1': { name: '数据平均数', subject: '数学基础' },

  // ========================== 高等数学 (AM) ==========================
  'AM-1-1': { name: '函数极限与连续', subject: '高等数学' },
  'AM-2-1': { name: '一元函数微分学', subject: '高等数学' },
  'AM-3-1': { name: '一元函数积分学', subject: '高等数学' },
  'AM-4-1': { name: '多元函数微积分', subject: '高等数学' },
  'AM-5-1': { name: '常微分方程', subject: '高等数学' },

  // ========================== 线性代数 (LA) ==========================
  'LA-1-1': { name: '行列式与矩阵运算', subject: '线性代数' },
  'LA-2-1': { name: '向量组线性相关与秩', subject: '线性代数' },
  'LA-3-1': { name: '线性方程组', subject: '线性代数' },
  'LA-4-1': { name: '特征值、特征向量与二次型', subject: '线性代数' },

  // ========================== 概率论与数理统计 (PR) ==========================
  'PR-1-1': { name: '随机事件与概率', subject: '概率论与数理统计' },
  'PR-2-1': { name: '随机变量及其分布', subject: '概率论与数理统计' },
  'PR-3-1': { name: '数字特征', subject: '概率论与数理统计' },
  'PR-4-1': { name: '大数定律与统计量', subject: '概率论与数理统计' },

  // ========================== 逻辑推理 (LOGIC) ==========================
  'LOGIC-1-1': { name: '必要条件与逆否推理', subject: '逻辑推理' },
  'LOGIC-1-2': { name: '选言推理', subject: '逻辑推理' },
  'LOGIC-2-1': { name: '加强论证', subject: '逻辑推理' },
  'LOGIC-2-2': { name: '论证错误识别', subject: '逻辑推理' },
  'LOGIC-2-3': { name: '论证分析综合', subject: '逻辑推理' },
  'LOGIC-3-1': { name: '分析推理与条件排列', subject: '逻辑推理' },

  // ========================== 写作 (WR) ==========================
  'WR-1-1': { name: '论说文审题与结构', subject: '写作' },
  'WR-1-2': { name: '论证有效性分析', subject: '写作' },

  // ========================== 教育学原理 (EP) ==========================
  'EP-1-1': { name: '教育与教育学的基本问题', subject: '教育学原理' },
  'EP-2-1': { name: '教育目的与培养目标', subject: '教育学原理' },
  'EP-3-1': { name: '课程与课程改革', subject: '教育学原理' },
  'EP-4-1': { name: '教学过程与教学原则', subject: '教育学原理' },
  'EP-5-1': { name: '德育过程与德育原则', subject: '教育学原理' },

  // ========================== 中国教育史 (CEH) ==========================
  'CEH-1-1': { name: '先秦时期的教育形态', subject: '中国教育史' },
  'CEH-2-1': { name: '科举制度与学校教育', subject: '中国教育史' },
  'CEH-3-1': { name: '近代学制改革与新式教育', subject: '中国教育史' },
  'CEH-4-1': { name: '蔡元培的大学教育思想', subject: '中国教育史' },

  // ========================== 外国教育史 (FEH) ==========================
  'FEH-1-1': { name: '古希腊教育思想', subject: '外国教育史' },
  'FEH-2-1': { name: '夸美纽斯与近代教育学', subject: '外国教育史' },
  'FEH-3-1': { name: '杜威的实用主义教育理论', subject: '外国教育史' },
  'FEH-4-1': { name: '现代教育制度演进', subject: '外国教育史' },

  // ========================== 教育心理学 (PSY) ==========================
  'PSY-1-1': { name: '学习理论的主要流派', subject: '教育心理学' },
  'PSY-2-1': { name: '学习动机与成败归因', subject: '教育心理学' },
  'PSY-3-1': { name: '知识迁移与问题解决', subject: '教育心理学' },
  'PSY-4-1': { name: '品德形成与社会性发展', subject: '教育心理学' }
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
  },
  数学基础: {
    key: 'math',
    chapters: [
      { number: '1', name: '初等函数与数列', shortName: '函数与数列', focus: '函数代入计算与等差数列基础公式' },
      { number: '2', name: '概率基础', shortName: '概率基础', focus: '古典概率与简单随机事件计算' },
      { number: '3', name: '数据分析', shortName: '数据分析', focus: '平均数等基础统计指标' }
    ]
  },
  高等数学: {
    key: 'advanced_math',
    chapters: [
      { number: '1', name: '函数、极限与连续', shortName: '极限与连续', focus: '极限计算、连续性与间断点判断' },
      { number: '2', name: '一元函数微分学', shortName: '微分学', focus: '导数、微分、中值定理与应用' },
      { number: '3', name: '一元函数积分学', shortName: '积分学', focus: '不定积分、定积分与积分应用' },
      { number: '4', name: '多元函数微积分', shortName: '多元微积分', focus: '偏导数、全微分、重积分与曲线曲面积分' },
      { number: '5', name: '常微分方程', shortName: '微分方程', focus: '一阶与二阶常微分方程求解' }
    ]
  },
  线性代数: {
    key: 'linear_algebra',
    chapters: [
      { number: '1', name: '行列式与矩阵', shortName: '行列式矩阵', focus: '行列式性质、矩阵运算与逆矩阵' },
      { number: '2', name: '向量组与矩阵的秩', shortName: '向量与秩', focus: '线性相关、极大无关组与矩阵秩' },
      { number: '3', name: '线性方程组', shortName: '方程组', focus: '齐次与非齐次线性方程组的解结构' },
      { number: '4', name: '特征值、特征向量与二次型', shortName: '特征值与二次型', focus: '相似对角化、正定判断与标准形' }
    ]
  },
  概率论与数理统计: {
    key: 'probability',
    chapters: [
      { number: '1', name: '随机事件与概率', shortName: '随机事件', focus: '条件概率、独立性与全概率公式' },
      { number: '2', name: '随机变量及其分布', shortName: '随机变量', focus: '离散型、连续型与常见分布' },
      { number: '3', name: '数字特征', shortName: '数字特征', focus: '期望、方差、协方差与相关系数' },
      { number: '4', name: '大数定律与数理统计', shortName: '统计', focus: '统计量、抽样分布与参数估计' }
    ]
  },
  逻辑推理: {
    key: 'logic',
    chapters: [
      { number: '1', name: '形式推理', shortName: '形式推理', focus: '必要条件、逆否命题与选言推理' },
      { number: '2', name: '论证分析', shortName: '论证分析', focus: '加强论证与常见论证错误识别' }
    ]
  },
  写作: {
    key: 'writing',
    chapters: [
      { number: '1', name: '论说文写作', shortName: '论说文', focus: '审题立意、结构组织与基本论证表达' }
    ]
  },
  教育学原理: {
    key: 'principles',
    chapters: [
      { number: '1', name: '教育与教育学', shortName: '教育学基础', focus: '教育概念、教育学对象与发展脉络' },
      { number: '2', name: '教育目的', shortName: '教育目的', focus: '教育目的、培养目标与人的全面发展' },
      { number: '3', name: '课程', shortName: '课程', focus: '课程理论、课程实施与课程改革' },
      { number: '4', name: '教学', shortName: '教学', focus: '教学过程、原则、方法与组织形式' },
      { number: '5', name: '德育', shortName: '德育', focus: '德育过程、原则与途径' }
    ]
  },
  中国教育史: {
    key: 'cn_history',
    chapters: [
      { number: '1', name: '古代教育的形成', shortName: '古代教育', focus: '先秦至汉唐时期教育制度与思想' },
      { number: '2', name: '科举与学校教育', shortName: '科举与学校', focus: '隋唐宋元明清学校教育与科举制度' },
      { number: '3', name: '近代教育转型', shortName: '近代转型', focus: '近代学制改革与新式教育兴起' },
      { number: '4', name: '教育家的实践与思想', shortName: '教育家', focus: '蔡元培等近现代教育家的教育主张' }
    ]
  },
  外国教育史: {
    key: 'foreign_history',
    chapters: [
      { number: '1', name: '古代西方教育', shortName: '古代西方', focus: '古希腊、古罗马教育传统与思想' },
      { number: '2', name: '近代教育学形成', shortName: '近代教育学', focus: '夸美纽斯等近代教育思想家' },
      { number: '3', name: '现代教育思想', shortName: '现代教育思想', focus: '杜威等现代教育理论与流派' },
      { number: '4', name: '现代教育制度', shortName: '现代制度', focus: '现代学校制度与教育发展趋势' }
    ]
  },
  教育心理学: {
    key: 'psychology',
    chapters: [
      { number: '1', name: '学习理论', shortName: '学习理论', focus: '行为主义、认知主义与建构主义' },
      { number: '2', name: '学习动机', shortName: '学习动机', focus: '动机理论、归因与学习坚持' },
      { number: '3', name: '迁移与问题解决', shortName: '迁移与问题解决', focus: '知识迁移、策略与问题解决过程' },
      { number: '4', name: '品德与社会性发展', shortName: '品德发展', focus: '品德形成、社会性与人格发展' }
    ]
  }
}

export function getSyllabusSubjectNameByKey(subjectKey) {
  const normalizedSubjectKey = String(subjectKey || '').trim()
  return (
    Object.entries(SUBJECT_META).find(([, meta]) => String(meta?.key || '').trim() === normalizedSubjectKey)?.[0] || ''
  )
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
