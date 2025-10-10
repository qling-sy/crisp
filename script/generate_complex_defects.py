#!/usr/bin/env python3

"""
复合缺陷生成示例脚本

该脚本展示了如何使用复合缺陷生成器来创建复合缺陷结构，并将其集成到现有的工作流程中。
"""

import os
import logging
import argparse
import json
import yaml
from complex_defect_generator import ComplexDefectGenerator
from action import submit, chain
import asyncio

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

async def main():
    parser = argparse.ArgumentParser(description="生成并计算复合缺陷")
    parser.add_argument("-p", "--project-dir", required=True,
                        help="项目目录路径")
    parser.add_argument("-d", "--dopants", nargs="*", default=[],
                        help="掺杂元素列表")
    parser.add_argument("-m", "--max-distance", type=float, default=5.0,
                        help="两个缺陷之间的最大距离（埃）")
    parser.add_argument("-n", "--min-distance", type=float, default=0.3,
                        help="两个缺陷之间的最小距离（埃）")
    parser.add_argument("--submit", action="store_true",
                        help="生成后自动提交计算任务")
    
    args = parser.parse_args()
    
    # 确保项目目录存在
    project_dir = os.path.abspath(args.project_dir)
    if not os.path.exists(project_dir):
        logging.error(f"项目目录不存在: {project_dir}")
        return
    
    # 检查defect目录是否存在
    defect_dir = os.path.join(project_dir, "defect")
    if not os.path.exists(defect_dir):
        logging.error(f"缺陷目录不存在: {defect_dir}")
        logging.error("请先运行semi-auto.py创建基本缺陷目录")
        return
    
    # 检查超胞信息文件是否存在
    supercell_info_path = os.path.join(defect_dir, "supercell_info.json")
    if not os.path.exists(supercell_info_path):
        logging.error(f"超胞信息文件不存在: {supercell_info_path}")
        return
    
    # 切换到缺陷目录
    os.chdir(defect_dir)
    logging.info(f"当前工作目录: {os.getcwd()}")
    
    # 备份原始的defect_in.yaml（如果存在）
    if os.path.exists("defect_in.yaml"):
        with open("defect_in.yaml", "r") as f:
            original_defects = yaml.safe_load(f)
        with open("defect_in.yaml.bak", "w") as f:
            yaml.dump(original_defects, f, default_flow_style=None)
        logging.info("已备份原始的defect_in.yaml到defect_in.yaml.bak")
    
    # 创建复合缺陷生成器
    generator = ComplexDefectGenerator(
        supercell_info_path,
        max_distance=args.max_distance,
        min_distance=args.min_distance
    )
    
    # 生成单缺陷
    logging.info("生成单缺陷...")
    single_defects = generator.generate_single_defects(args.dopants)
    
    # 生成复合缺陷
    logging.info("生成复合缺陷...")
    complex_defects = generator.generate_complex_defects(single_defects)
    
    # 合并单缺陷和复合缺陷
    all_defects = {}
    for defect in single_defects:
        all_defects[defect.name] = list(defect.charges)
    all_defects.update(complex_defects)
    
    # 保存到defect_in.yaml
    with open("defect_in.yaml", "w") as f:
        yaml.dump(all_defects, f, default_flow_style=None)
    logging.info(f"缺陷配置已保存到: defect_in.yaml")
    
    # 创建复合缺陷结构
    logging.info("创建复合缺陷结构...")
    generator.create_complex_defect_structures(complex_defects)
    
    # 为每个复合缺陷目录生成VASP输入文件
    logging.info("为复合缺陷生成VASP输入文件...")
    for complex_name, charges in complex_defects.items():
        for charge in charges:
            dir_name = f"{complex_name}_{charge}"
            if os.path.exists(dir_name) and not os.path.exists(f"{dir_name}/INCAR"):
                logging.info(f"为{dir_name}生成VASP输入文件")
                os.system(f"cd {dir_name}; vise vs -x pbesol -t defect -k 0.1 --options set_hubbard_u True -uis NSW 50 SIGMA 0.02 LORBIT 11")
    
    # 如果指定了--submit参数，提交计算任务
    if args.submit:
        logging.info("提交perfect目录的计算任务...")
        if not os.path.exists("perfect/status.json"):
            submit(["vasp"], os.path.join(os.getcwd(), "perfect"))
        
        logging.info("提交复合缺陷计算任务...")
        await chain(["vasp"], os.getcwd())
    
    logging.info("完成!")


if __name__ == "__main__":
    asyncio.run(main())