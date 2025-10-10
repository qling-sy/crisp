#!/bin/bash

# 创建两个空字符串来保存包含和不包含OUTCAR文件的目录
dirs_with_outcar=""
dirs_without_outcar=""

# 遍历当前目录下的所有子目录
for dir in $(find . -type d); do
    # 检查每个子目录中的OUTCAR文件
    if [ -f "${dir}/OUTCAR" ]; then
        # 如果存在，添加到包含OUTCAR文件的目录的字符串中
        dirs_with_outcar+="${dir} "
    else
        # 如果不存在，添加到不包含OUTCAR文件的目录的字符串中
        dirs_without_outcar+="${dir} "
    fi
done

# 在一行中打印出包含和不包含OUTCAR文件的目录
echo "Directories with OUTCAR file: ${dirs_with_outcar}"
echo "Directories without OUTCAR file: ${dirs_without_outcar}"
