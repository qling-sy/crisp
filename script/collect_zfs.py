#!/home/duguex/.conda/envs/pydefect/bin/python

import json
from tqdm import tqdm
import os
import numpy as np
from pymatgen.io.vasp import Outcar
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
            
            return zfs_matrix
        else:
            return None
        
    except Exception as e:
        print(f"读取 {directory} 时出错: {e}")
        return None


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

    directories = []
    zfs_list = []
    for directory, zfs_matrix in zfs_data_dict.items():
        directories.append(directory)
        zfs_list.append(zfs_matrix)

    output_file = "zfs_data.json"
    with open(output_file, "w") as f:
        json.dump({"directories": directories, "zfs_list": zfs_list}, f)

if __name__ == "__main__":
    main()
