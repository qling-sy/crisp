#!/home/duguex/.conda/envs/pydefect/bin/python

import os
import shutil
import re
from pymatgen.io.vasp import Incar
import subprocess
import sys

# 要复制的文件列表
files_to_copy = ['INCAR', 'POSCAR', 'POTCAR', 'KPOINTS', 'CHGCAR', 'WAVECAR']

def get_electrons_from_outcar():
    """从OUTCAR读取电子数"""
    if not os.path.exists('OUTCAR'):
        print("错误: OUTCAR 文件不存在")
        return None
    
    with open('OUTCAR', 'r') as f:
        content = f.read()
    
    # 匹配电子数，查找 NELECT 或 total number of electrons
    nelect_pattern1 = r'NELECT\s*=\s*([0-9.]+)'
    nelect_pattern2 = r'total number of electrons\s*=\s*([0-9.]+)'
    
    match1 = re.search(nelect_pattern1, content)
    match2 = re.search(nelect_pattern2, content)
    
    if match1:
        nelect = int(float(match1.group(1)))
        print(f"从OUTCAR读取 NELECT: {nelect}")
        return nelect
    elif match2:
        nelect = int(float(match2.group(1)))
        print(f"从OUTCAR读取总电子数: {nelect}")
        return nelect
    else:
        print("错误: 在OUTCAR中未找到电子数信息")
        return None

def get_nupdown_from_incar():
    """从INCAR读取NUPDOWN值"""
    if not os.path.exists('INCAR'):
        print("错误: INCAR 文件不存在")
        return 0
    
    incar = Incar.from_file('INCAR')
    nupdown = incar.get('NUPDOWN', 0)
    print(f"从INCAR读取 NUPDOWN: {nupdown}")
    return nupdown

def create_calculation_dir(dir_name, nupdown_original, nelect_original, swap_fermi=False):
    """创建计算目录并复制文件"""
    if not os.path.exists(dir_name):
        os.makedirs(dir_name)
        print(f"创建目录: {dir_name}")
    
    # 复制文件
    for file in files_to_copy:
        if os.path.exists(file):
            shutil.copy2(file, os.path.join(dir_name, file))
            print(f"复制 {file} 到 {dir_name}")
        else:
            print(f"警告: {file} 不存在，跳过复制")
    
    # 更新INCAR
    incar_path = os.path.join(dir_name, 'INCAR')
    incar = Incar.from_file(incar_path)
    
    # 计算新的参数值
    nupdown_new = nupdown_original - 2
    nelect_half = int(nelect_original / 2)
    AMIX=0.4
    BMIX=0.1
    AMIX_MAG=0.4
    BMIX_MAG=1.0
    # 基本参数设置
    incar.update({
        'ALGO': 'All',
        'AMIX': AMIX,
        'AMIX_MAG': AMIX_MAG,
        'BMIX': BMIX,
        'BMIX_MAG': BMIX_MAG,
        'LDMATRIX': True,
        'NELM': 200,
        'NSW': 0,
        'ISMEAR': -2,
        'NUPDOWN': nupdown_new
    })
    
    # 设置FERWE和FERDO
    if swap_fermi:
        incar['FERWE'] = f"{nelect_half}*1 5000*0"
        incar['FERDO'] = f"{nelect_half-1}*1 0 1 5000*0"
    else:
        incar['FERWE'] = f"{nelect_half-1}*1 0 1 5000*0"
        incar['FERDO'] = f"{nelect_half}*1 5000*0"
    
    # 写入新的INCAR
    incar.write_file(incar_path)
    print(f"更新 {dir_name}/INCAR 完成")
    print(f"  NUPDOWN: {nupdown_original} -> {nupdown_new}")
    print(f"  FERWE: {incar['FERWE']}")
    print(f"  FERDO: {incar['FERDO']}")


def run_vasp():
    """运行VASP计算"""
    current_dir = os.getcwd()
    for path in ["s+", "s-"]:
        if os.path.isdir(path):
            print(f"进入目录: {path}")
            os.chdir(path)
            print("执行 run_vasp.py")
            subprocess.run(["run_vasp.py"])
            os.chdir(current_dir)
            print("返回上级目录\n")

# 主程序
def main():
    # 从OUTCAR获取电子数
    nelect_original = get_electrons_from_outcar()
    if nelect_original is None:
        return
    
    # 从INCAR获取NUPDOWN
    nupdown_original = get_nupdown_from_incar()
    
    print("\n" + "="*50)
    print(f"使用参数: NELECT = {nelect_original}, NUPDOWN = {nupdown_original}")
    print("="*50)
    
    # 创建第一个计算目录（不交换）
    print("\n创建第一个计算目录...")
    create_calculation_dir('s+', nupdown_original, nelect_original, swap_fermi=False)

    print("\n" + "="*50)

    # 创建第二个计算目录（交换FERWE和FERDO）
    print("\n创建第二个计算目录...")
    create_calculation_dir('s-', nupdown_original, nelect_original, swap_fermi=True)

    print("\n" + "="*50)
    print("完成！两个计算目录已创建：")
    print(f"calc1: NUPDOWN = {nupdown_original-2}")
    print(f"       FERWE = {nelect_original/2-1}*1 0 1 5000*0")
    print(f"       FERDO = {nelect_original/2}*1 5000*0")
    print(f"calc2: NUPDOWN = {nupdown_original-2}")
    print(f"       FERWE = {nelect_original/2}*1 5000*0") 
    print(f"       FERDO = {nelect_original/2-1}*1 0 1 5000*0")

    # 运行VASP计算
    print("\n" + "="*50)
    print("开始运行VASP计算...")
    run_vasp()

if __name__ == "__main__":
    main()
