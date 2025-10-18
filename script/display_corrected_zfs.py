#!/home/duguex/.conda/envs/pydefect/bin/python

import json
from tqdm import tqdm
import os
import numpy as np
from pymatgen.io.vasp import Outcar
from pymatgen.core import Structure
import re

class ZFS_Outcar(Outcar):
    """专门用于读取ZFS性质的Outcar子类"""
    
    def __init__(self, filename):
        super().__init__(filename)
    
    def read_zero_field_splitting(self):
        """读取零场分裂张量数据"""
        header_pattern1 = (
            r"Spin-spin contribution to zero-field splitting tensor \(MHz\)"
            r"\s*\-+\s*"
            r"D_xx\s+D_yy\s+D_zz\s+D_xy\s+D_xz\s+D_yz\s*"
            r"\-+"
        )
        row_pattern1 = r"\s*" + r"\s+".join([r"([-]?\d+\.\d+)"] * 6)
        footer_pattern = r"\-+"

        zfs_tensor = self.read_table_pattern(
            header_pattern1,
            row_pattern1,
            footer_pattern,
            postprocess=float,
            last_one_only=True,
        )
        
        if zfs_tensor:
            self.data["zero_field_splitting"] = zfs_tensor[0]

def tensor_to_matrix(tensor_components):
    """将张量分量转换为3x3矩阵"""
    # 输入顺序: [D_xx, D_yy, D_zz, D_xy, D_xz, D_yz]
    # 输出3x3对称矩阵
    return [
        [tensor_components[0], tensor_components[3], tensor_components[4]],
        [tensor_components[3], tensor_components[1], tensor_components[5]],
        [tensor_components[4], tensor_components[5], tensor_components[2]]
    ]



def read_zfs_from_directory(directory):
    """从单个目录读取ZFS数据"""
    outcar_path = f"{directory}/OUTCAR"
    
    if not os.path.exists(outcar_path):
        return None
    
    try:
        outcar = ZFS_Outcar(outcar_path)
        outcar.read_zero_field_splitting()
        
        if "zero_field_splitting" in outcar.data:
            zfs_tensor = outcar.data["zero_field_splitting"]
            zfs_matrix = tensor_to_matrix(zfs_tensor)
            
            return {
                "directory": directory,
                "zfs_matrix": zfs_matrix,
            }
        else:
            return None
        
    except Exception as e:
        print(f"读取 {directory} 时出错: {e}")
        return None

# # 计算特征值和特征向量
# eigenvalues, eigenvectors = np.linalg.eig(zfs_matrix)

def find_directory_groups(directories):
    """识别目录组:处理当前目录和子目录的情况"""
    groups = {}
    
    
    for directory in directories:
        
        # 情况1: 当前目录作为主目录
        if directory == '.':
            if 's+' in directories and 's-' in directories:
                groups['.'] = {
                    'main': '.',
                    's_plus': 's+',
                    's_minus': 's-'
                }
        
        # 情况2: 子目录作为主目录
        else:
            s_plus = f"{directory}/s+" if f"{directory}/s+" in directories else None
            s_minus = f"{directory}/s-" if f"{directory}/s-" in directories else None
            
            if s_plus and s_minus:
                groups[directory] = {
                    'main': directory,
                    's_plus': s_plus,
                    's_minus': s_minus
                }
    
    return groups

def find_directory_pair(directories):
    pairs = {}

    # 提取前缀和对应的 s+ s- 对
    pattern = r'^(\d+)/s([+-])$'

    for directory in directories:
        match = re.match(pattern, directory)
        if match:
            prefix = match.group(1)
            sign = match.group(2)
            if prefix not in pairs:
                pairs[prefix] = {'s+': None, 's-': None}
            pairs[prefix][f's{sign}'] = directory

    print(pairs)
    
    return pairs

def calculate_average_zfs(s_plus_zfs, s_minus_zfs):
    """计算平均的ZFS张量:(s+ + s-)/2"""
    s_plus_matrix = np.array(s_plus_zfs['zfs_matrix'])
    s_minus_matrix = np.array(s_minus_zfs['zfs_matrix'])
    
    # 计算修正张量
    average_s_matrix = (s_plus_matrix + s_minus_matrix) * .5
    
    return average_s_matrix.tolist()


def calculate_corrected_zfs(main_zfs, s_plus_zfs, s_minus_zfs):
    """计算修正的ZFS张量:主目录 - (s+ + s-)/2"""
    main_matrix = np.array(main_zfs['zfs_matrix'])
    s_plus_matrix = np.array(s_plus_zfs['zfs_matrix'])
    s_minus_matrix = np.array(s_minus_zfs['zfs_matrix'])
    
    # 计算修正张量
    average_s_matrix = (s_plus_matrix + s_minus_matrix) * .5
    corrected_matrix = (main_matrix - average_s_matrix) * .5
    
    # 计算修正张量的特征值
    corrected_eigenvalues, corrected_eigenvectors = np.linalg.eig(corrected_matrix)
    
    return {
        'corrected_matrix': corrected_matrix.tolist(),
        'corrected_eigenvalues': corrected_eigenvalues.tolist(),
    }

def print_zfs_comparison(group_name, main_zfs, s_plus_zfs, s_minus_zfs, corrected_data):
    """打印目录组的ZFS比较结果"""
    print("=" * 100)
    print(f"📁 目录组: {group_name}")
    print("=" * 100)
    
    # 打印修正结果
    print("🔧 修正后的ZFS张量 (主目录 - (s+ + s-)/2):")
    corrected_matrix = np.array(corrected_data['corrected_matrix'])
    corrected_eigenvalues = np.array(corrected_data['corrected_eigenvalues'])
    
    print("  修正张量矩阵 (MHz):")
    for i, row in enumerate(corrected_matrix):
        print(f"    [{row[0]:>12.6f}  {row[1]:>12.6f}  {row[2]:>12.6f}]")
    
    print(f"  修正特征值 (MHz): {corrected_eigenvalues[0]:.6f}, {corrected_eigenvalues[1]:.6f}, {corrected_eigenvalues[2]:.6f}")
    
    # 计算D和E参数
    sorted_eigenvalues = np.sort(corrected_eigenvalues)
    D = 1.5 * sorted_eigenvalues[2]  # D = 3/2 * D_zz
    E = 0.5 * (sorted_eigenvalues[1] - sorted_eigenvalues[0])  # E = (D_xx - D_yy)/2
    
    print(f"  修正D参数: {D:.6f} MHz")
    print(f"  修正E参数: {E:.6f} MHz")
    if abs(D) > 1e-10:
        print(f"  修正E/D比值: {E/D:.6f}")
    
    print()

def main():
    """主函数:处理目录组并计算修正ZFS"""
    print("🔍 扫描ZFS数据并识别目录组")
    print("=" * 80)
    
    # 获取所有包含OUTCAR的目录（包括子目录）
    directories = []
    for root, dirs, files in os.walk('.'):
        if 'OUTCAR' in files:
            # 移除开头的 './'
            dir_path = root[2:] if root.startswith('./') else root
            if dir_path:  # 排除当前目录
                directories.append(dir_path)
    
    print(f"找到 {len(directories)} 个包含OUTCAR的目录")
    
    # 读取所有ZFS数据
    print("\n📖 正在读取ZFS数据...")
    zfs_data_dict = {}
    
    for directory in tqdm(directories, desc="读取目录"):
        data = read_zfs_from_directory(directory)
        if data:
            zfs_data_dict[directory] = data
    
    print(f"✅ 成功读取 {len(zfs_data_dict)} 个目录的ZFS数据")
    
    # 识别目录组
    directory_groups = find_directory_groups(list(zfs_data_dict.keys()))
    print(f"🔍 找到 {len(directory_groups)} 个完整的目录组")
    
    if not directory_groups:
        print("❌ 未找到完整的目录组（主目录 + s+ + s-）")
        return
    
    # 处理每个目录组
    results = []
    
    print("\n" + "=" * 80)
    print("📊 开始处理目录组并计算修正ZFS")
    print("=" * 80)
    
    for group_name, group_dirs in directory_groups.items():
        main_dir = group_dirs['main']
        s_plus_dir = group_dirs['s_plus']
        s_minus_dir = group_dirs['s_minus']
        
        if (main_dir in zfs_data_dict and 
            s_plus_dir in zfs_data_dict and 
            s_minus_dir in zfs_data_dict):
            
            main_zfs = zfs_data_dict[main_dir]
            s_plus_zfs = zfs_data_dict[s_plus_dir]
            s_minus_zfs = zfs_data_dict[s_minus_dir]
            
            # 计算修正ZFS
            corrected_data = calculate_corrected_zfs(main_zfs, s_plus_zfs, s_minus_zfs)
            
            # 打印结果
            print_zfs_comparison(group_name, main_zfs, s_plus_zfs, s_minus_zfs, corrected_data)
            
            # 保存结果
            group_result = {
                'group_name': group_name,
                'main_directory': main_zfs,
                's_plus_directory': s_plus_zfs,
                's_minus_directory': s_minus_zfs,
                'corrected_zfs': corrected_data
            }
            results.append(group_result)
    
    # 保存到JSON文件
    output_file = "corrected_zfs_groups.json"
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2)
    
    print(f"💾 修正ZFS数据已保存到: {output_file}")
    print(f"✅ 成功处理 {len(results)} 个目录组")

    print(list(zfs_data_dict.keys()))

    directory_pairs = find_directory_pair(list(zfs_data_dict.keys()))

    print(f"🔍 找到 {len(directory_pairs)} 个完整的目录对")

    results = []

    for pair_name, pair_dirs in directory_pairs.items():
        s_plus_dir = pair_dirs['s+']
        s_minus_dir = pair_dirs['s-']
        
        if (s_plus_dir in zfs_data_dict and 
            s_minus_dir in zfs_data_dict):
            
            s_plus_zfs = zfs_data_dict[s_plus_dir]
            s_minus_zfs = zfs_data_dict[s_minus_dir]
            
            # 计算修正ZFS
            average_data = calculate_average_zfs(s_plus_zfs, s_minus_zfs)
            
            # 保存结果
            pair_result = {
                'pair_name': pair_name,
                's_plus_directory': s_plus_zfs,
                's_minus_directory': s_minus_zfs,
                'average_zfs': average_data
            }
            results.append(pair_result)

    output_file = "average_zfs_pairs.json"
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    main()
