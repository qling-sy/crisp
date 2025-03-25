---
title: resource_management
date: 2024-06-15 21:06:39
tags:
---

# python ssh

Paramiko

在不同集群本地部署不同版本的命令
通过控制节点统一调度

核心知识点（亮点）：

1. Python连接远程Linux服务器
2. 执行命令并返回结果
3. 上传文件到远程Linux服务器
4. 从远程Linux下载文件

# 安装paramiko库

pip install ecdsa
pip install Crypto
pip install Twisted
pip install paramiko

# paramiko核心组件

SSH组件：SSHClient，作用类似于Linux的ssh命令，用于执行远程命令。

SFTP组件：SFTPClient，作用类似于Linux的sftp命令，用于文件上传、下载、修改文件权限等。

## SSHClient
SSHClient常用方法介绍

```python
import paramiko
ip = "远程Linux的IP地址"
port = 22
user = "root"
password = "密码"

# 创建SSHClient 实例对象
ssh = paramiko.SSHClient()
# 调用方法，表示没有存储远程机器的公钥，允许访问
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
# 连接远程机器，地址，端口，用户名密码
ssh.connect(ip, port, user, password, timeout=10)

# 输入linux命令
command1 = "ls"
ssh.exec_command(command1)
# stdout 为正确输出，stderr为错误输出
stdin, stdout, stderr = ssh.exec_command(command2)
# 输出命令执行结果
result = stdout.read()
print(result)

# 输入linux命令
command = "cd /www/wwwroot ;ls"
stdin, stdout, stderr = ssh.exec_command(command)
# 输出命令执行结果
result = stdout.read()
# bytes 转 str
result = str(result)
result = result.split('\\n')
for i in result:
     print(i)
```

## SFTPClient
SFTPClient常用方法介绍

```python

# 获取Transport实例
tran = paramiko.Transport(('远程Linux的ip', 22))
# 连接SSH服务端，使用password
tran.connect(username="用户名", password='密码')
# 获取SFTP实例
sftp = paramiko.SFTPClient.from_transport(tran)

# 设置上传的本地/远程文件路径
localpath = "D:/公众号/0603/辰哥.txt"
remotepath = "/www/wwwroot//辰哥.txt"

# 执行上传动作
sftp.put(localpath, remotepath)
# 关闭连接
tran.close()

# 下载文件
localpath2 = "D:/公众号/0603/Python研究者.txt"
remotepath2 = "/www/wwwroot/Python研究者.txt"
# 执行下载动作
sftp.get(remotepath2, localpath2)
# 关闭连接
tran.close()
```



```python
import paramiko
import time
import os

def creat_path(Dir):
	# localPath = filePath.rpartition("/")[0]
	if not os.path.exists(Dir):
		os.makedirs(Dir)	

def save_log(content):
	creat_path('log')
	log = open('log/log'+time.strftime("_%Y-%m-%d", time.localtime())+'.txt', "a")
	log.write(time.strftime("%Y-%m-%d %H:%M:%S ", time.localtime()) + content +"\n")

class SFTPConnector:
	# paramiko log
	creat_path('./log/paramiko/')
	paramiko.util.log_to_file('./log/paramiko/log' + time.strftime("_%Y-%m-%d", time.localtime()))

	def __init__(self, hostname, port, username, password, keyFile):
		self.hostname = hostname
		self.port = port
		self.username = username
		self.password = password
		self.keyFile = keyFile

		self.transport = self._init_transport()
		self.sftpClient = self._init_sftp_client()

	def _init_transport(self):
		# 配置私钥
		sftp_key = paramiko.RSAKey.from_private_key_file(self.keyFile,self.password)
		try:
			# 获取Transport会话实例
			transport = paramiko.Transport((self.hostname, self.port))
			# 连接SSH服务端
			# # 多重验证不能用connect
			# # transport.connect(username=username, password=password, pkey=sftp_key)
			# transport.connect()
			transport.start_client(event=None, timeout=15)
			transport.get_remote_server_key()
			transport.auth_publickey(username=self.username, key=sftp_key)
			# # multi-step authentication有bug
			# # tran.auth_password(username, password, event=None)
			# 手动发送二次验证 https://github.com/paramiko/paramiko/issues/894
			msg = paramiko.Message()
			msg.add_byte(paramiko.common.cMSG_USERAUTH_REQUEST)
			msg.add_string(self.username)
			msg.add_string('ssh-connection')
			msg.add_string('password')
			msg.add_boolean(False)
			# cast bytes or unicode to unicode
			py3_password = paramiko.py3compat.u(self.password)
			msg.add_string(py3_password)
			transport._send_message(msg)
			return transport
		except SSHException as e:
			save_log('++ERROR++ SSH connect exception:',e)

	def _init_sftp_client(self):
		try:
			# 获取SFTP实例
			sftpClient = paramiko.SFTPClient.from_transport(self.transport)
			return sftpClient	
		except Exception as e:
			save_log('++ERROR++ SFTP exception:',e)

```
how to login a remote server with both password and One-Time Password by paramiko

conda install conda-forge::pyotp
conda install anaconda::pip
pip install paramiko
*conda install anaconda::paramiko*

conda install conda-forge::pyotp; conda install anaconda::pip; pip install paramiko

import pandas as pd
from pymatgen.io.vasp import Incar

conda install -c conda-forge pymatgen pyotp paramiko pandas

# next terminal
[text](https://github.com/dushixiang/next-terminal)

# next-terminal

version: '3.3'
services:
  guacd:
    image: dushixiang/guacd:latest
    volumes:
      - ./data:/usr/local/next-terminal/data
    restart:
          always
  next-terminal:
    image: dushixiang/next-terminal:latest
    environment:
      DB: sqlite
      GUACD_HOSTNAME: guacd
      GUACD_PORT: 4822
    ports:
      - "8088:8088"
    volumes:
      - /etc/localtime:/etc/localtime
      - ./data:/usr/local/next-terminal/data
    restart:
      always

# semaphore

services:
  # uncomment this section and comment out the mysql section to use postgres instead of mysql
  #postgres:
    #restart: unless-stopped
    #image: postgres:14
    #hostname: postgres
    #volumes: 
    #  - semaphore-postgres:/var/lib/postgresql/data
    #environment:
    #  POSTGRES_USER: semaphore
    #  POSTGRES_PASSWORD: semaphore
    #  POSTGRES_DB: semaphore
  # if you wish to use postgres, comment the mysql service section below 
  mysql:
    restart: unless-stopped
    image: mysql:8.0
    hostname: mysql
    volumes:
      - semaphore-mysql:/var/lib/mysql
    environment:
      MYSQL_RANDOM_ROOT_PASSWORD: 'yes'
      MYSQL_DATABASE: semaphore
      MYSQL_USER: semaphore
      MYSQL_PASSWORD: semaphore
  semaphore:
    restart: unless-stopped
    ports:
      - 3000:3000
    image: semaphoreui/semaphore:latest
    environment:
      SEMAPHORE_DB_USER: semaphore
      SEMAPHORE_DB_PASS: semaphore
      SEMAPHORE_DB_HOST: mysql # for postgres, change to: postgres
      SEMAPHORE_DB_PORT: 3306 # change to 5432 for postgres
      SEMAPHORE_DB_DIALECT: mysql # for postgres, change to: postgres
      SEMAPHORE_DB: semaphore
      SEMAPHORE_PLAYBOOK_PATH: /tmp/semaphore/
      SEMAPHORE_ADMIN_PASSWORD: changeme
      SEMAPHORE_ADMIN_NAME: admin
      SEMAPHORE_ADMIN_EMAIL: admin@localhost
      SEMAPHORE_ADMIN: admin
      SEMAPHORE_ACCESS_KEY_ENCRYPTION: gs72mPntFATGJs9qK0pQ0rKtfidlexiMjYCH9gWKhTU=
      SEMAPHORE_LDAP_ACTIVATED: 'no' # if you wish to use ldap, set to: 'yes' 
      SEMAPHORE_LDAP_HOST: dc01.local.example.com
      SEMAPHORE_LDAP_PORT: '636'
      SEMAPHORE_LDAP_NEEDTLS: 'yes'
      SEMAPHORE_LDAP_DN_BIND: 'uid=bind_user,cn=users,cn=accounts,dc=local,dc=shiftsystems,dc=net'
      SEMAPHORE_LDAP_PASSWORD: 'ldap_bind_account_password'
      SEMAPHORE_LDAP_DN_SEARCH: 'dc=local,dc=example,dc=com'
      SEMAPHORE_LDAP_SEARCH_FILTER: "(\u0026(uid=%s)(memberOf=cn=ipausers,cn=groups,cn=accounts,dc=local,dc=example,dc=com))"
    depends_on:
      - mysql # for postgres, change to: postgres
volumes:
  semaphore-mysql: # to use postgres, switch to: semaphore-postgres


how to deal "sh: .ssh/authorized_keys: Permission denied" when doing ssh-copy-id on remote server?
~/.ssh/authorized_keys
