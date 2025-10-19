import torch
import numpy as np
from e3nn.io import CartesianTensor
import json

# 创建CartesianTensor对象并转换
cartesian_tensor = CartesianTensor("ij")


def matrix_to_5d_vector(matrix, cartesian_tensor=cartesian_tensor):
    """
    将3x3矩阵转换为5维向量

    参数:
    matrix: 3x3的numpy数组或列表的列表

    返回:
    5维numpy数组
    """
    # 转换为torch tensor
    matrix_tensor = torch.from_numpy(matrix)

    return cartesian_tensor.from_cartesian(matrix_tensor).numpy()[:, -5:]


def vector_5d_to_matrix(vector_5d, cartesian_tensor=cartesian_tensor):
    """
    将5维向量还原为3x3矩阵

    参数:
    vector_5d: 5维numpy数组或列表
    original_tensor: 可选的原始完整张量（用于保持前几个分量）

    返回:
    3x3 numpy数组
    """

    # 创建一个默认的完整张量（前几个分量为0，后5个为输入向量）
    # 注意：这里需要知道完整张量的长度，通常为9
    full_tensor = np.zeros((vector_5d.shape[0], 9))
    full_tensor[:, -5:] = vector_5d

    return cartesian_tensor.to_cartesian(torch.from_numpy(full_tensor)).numpy()


# 使用示例
if __name__ == "__main__":
    
    # with open(output_file, "w") as f:
    #     json.dump({"directories": directories, "zfs_list": zfs_list}, f)
    with open("zfs_data.json", "r") as f:
        data = json.load(f)
        zfs_list = data["zfs_list"]
    
    zfs_list = np.array(zfs_list)
    vector_5d = matrix_to_5d_vector(zfs_list)
    # reconstructed_matrix = vector_5d_to_matrix(vector_5d)
    data["5d"] = vector_5d.tolist()

    with open("zfs_data.json", "w") as f:
        json.dump(data, f)
