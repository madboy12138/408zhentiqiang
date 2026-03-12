export const SYLLABUS = {
  // ========================== 数据结构 (DS) ==========================
  'DS-1-1': { name: '时间与空间复杂度分析', subject: '数据结构' },
  'DS-2-1': { name: '线性表-顺序存储', subject: '数据结构' },
  'DS-2-2': { name: '线性表-链式存储', subject: '数据结构' },
  'DS-3-1': { name: '栈与队列的基本性质', subject: '数据结构' },
  'DS-3-2': { name: '栈与队列的应用 (括号匹配/表达式)', subject: '数据结构' },
  'DS-3-3': { name: '特殊矩阵的压缩存储', subject: '数据结构' },
  'DS-4-1': { name: '树与二叉树的定义与性质', subject: '数据结构' },
  'DS-4-2': { name: '二叉树的遍历 (先中后/层序)', subject: '数据结构' },
  'DS-4-3': { name: '树、森林与二叉树的转换', subject: '数据结构' },
  'DS-4-4': { name: '线索二叉树/哈夫曼树/并查集', subject: '数据结构' },
  'DS-5-1': { name: '图的基本概念与存储 (邻接矩阵/表)', subject: '数据结构' },
  'DS-5-2': { name: '图的遍历 (BFS/DFS)', subject: '数据结构' },
  'DS-5-3': { name: '最小生成树 (Prim/Kruskal)', subject: '数据结构' },
  'DS-5-4': { name: '最短路径 (Dijkstra/Floyd)', subject: '数据结构' },
  'DS-5-5': { name: '拓扑排序与关键路径 (AOE网)', subject: '数据结构' },
  'DS-6-1': { name: '顺序查找与折半查找', subject: '数据结构' },
  'DS-6-2': { name: '树型查找 (BST/AVL/红黑树/B树)', subject: '数据结构' },
  'DS-6-3': { name: '散列表 (Hash Table)', subject: '数据结构' },
  'DS-7-1': { name: '插入排序/交换排序 (冒泡/快排)', subject: '数据结构' },
  'DS-7-2': { name: '选择排序/归并排序/基数排序', subject: '数据结构' },

  // ========================== 计算机组成原理 (CO) ==========================
  'CO-1-1': { name: '计算机系统性能指标 (CPI/MIPS)', subject: '组成原理' },
  'CO-2-1': { name: '数制与编码 (原补反移)', subject: '组成原理' },
  'CO-2-2': { name: '定点数/浮点数的表示与运算', subject: '组成原理' },
  'CO-3-1': { name: '存储器分类与性能指标', subject: '组成原理' },
  'CO-3-2': { name: '主存与 CPU 的连接 (扩容/译码)', subject: '组成原理' },
  'CO-3-3': { name: '高速缓冲存储器 (Cache) 原理与映射', subject: '组成原理' },
  'CO-3-4': { name: '虚拟存储器 (页式/段式)', subject: '组成原理' },
  'CO-4-1': { name: '指令格式与寻址方式', subject: '组成原理' },
  'CO-5-1': { name: 'CPU 控制器设计 (硬布线/微程序)', subject: '组成原理' },
  'CO-5-2': { name: '指令流水线 (影响因素/性能)', subject: '组成原理' },
  'CO-5-3': { name: '多处理器与向量处理', subject: '组成原理' },
  'CO-6-1': { name: '总线标准与仲裁', subject: '组成原理' },
  'CO-7-1': { name: 'I/O 接口与中断系统', subject: '组成原理' },
  'CO-7-2': { name: 'DMA 方式', subject: '组成原理' },

  // ========================== 操作系统 (OS) ==========================
  'OS-1-1': { name: '操作系统引导与系统调用', subject: '操作系统' },
  'OS-2-1': { name: '进程状态切换与 PCB', subject: '操作系统' },
  'OS-2-2': { name: '线程模型', subject: '操作系统' },
  'OS-2-3': { name: '处理机调度算法 (FCFS/RR/SPF)', subject: '操作系统' },
  'OS-2-4': { name: '同步与互斥 (信号量/PV操作)', subject: '操作系统' },
  'OS-2-5': { name: '死锁判定与避免 (银行家算法)', subject: '操作系统' },
  'OS-3-1': { name: '内存分配管理 (连续/非连续)', subject: '操作系统' },
  'OS-3-2': { name: '请求分页存储管理 (置换算法)', subject: '操作系统' },
  'OS-4-1': { name: '文件系统结构与目录', subject: '操作系统' },
  'OS-4-2': { name: '文件实现 (索引/FAT) 与磁盘调度', subject: '操作系统' },
  'OS-5-1': { name: 'I/O 核心子系统与假脱机 (SPOOLing)', subject: '操作系统' },

  // ========================== 计算机网络 (CN) ==========================
  'CN-1-1': { name: 'OSI/TCP-IP 体系结构', subject: '计算机网络' },
  'CN-2-1': { name: '物理层传输介质与设备 (集线器)', subject: '计算机网络' },
  'CN-3-1': { name: '数据链路层流量控制与可靠传输', subject: '计算机网络' },
  'CN-3-2': { name: '介质访问控制 (CSMA/CD/CA)', subject: '计算机网络' },
  'CN-3-3': { name: '以太网交换机与 VLAN', subject: '计算机网络' },
  'CN-4-1': { name: 'IP 地址、子网划分与 CIDR', subject: '计算机网络' },
  'CN-4-2': { name: '路由协议 (RIP/OSPF/BGP)', subject: '计算机网络' },
  'CN-4-3': { name: 'ICMP/ARP/DHCP 协议', subject: '计算机网络' },
  'CN-5-1': { name: 'UDP 与 TCP 段结构', subject: '计算机网络' },
  'CN-5-2': { name: 'TCP 流量控制与拥塞控制', subject: '计算机网络' },
  'CN-6-1': { name: '应用层协议 (DNS/FTP/HTTP/E-mail)', subject: '计算机网络' }
}

export function getSyllabusPointName(pointId) {
  return SYLLABUS[pointId]?.name || pointId
}

export function getOrderedPointEntriesBySubject(subjectName) {
  return Object.entries(SYLLABUS)
    .filter(([, point]) => point.subject === subjectName)
    .map(([id, point], index) => ({ id, ...point, order: index }))
}
