### rover_http_server  

  Python Http Ap Server  
  Python による、Http プロトコルで、ROS2 Node の Start / Stop に対応した、超かんたん Aplication Server です。  
  [RoverControl](https://github.com/tosa-no-onchan/RoverControl)  
  の、サーバー側のプログラムです。  
  上記と、セットで、動作させてみとうせ!!  
  
#### 1. 開発環境  
Ubuntu 24.04  
Ros2: Jazzy  

#### 2. ダウンロード と、Run  

  $ git clone https://github.com/tosa-no-onchan/rover_http_server.git  
  $ cd rover_http_server  
  $ hostname -I  
  注) 上記で表示される、ip を、Android SP の RoverControl で、指定します。  
  $ python3 rover_http_server.py --port 8080 --no-ros2  
  
### 3. 参照  

  [Android スマホを、インターネットのGateWay にする。](https://www.netosa.com/blog/2025/08/android-gateway.html)  
  
