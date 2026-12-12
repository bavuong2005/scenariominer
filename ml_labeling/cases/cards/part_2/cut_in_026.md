# Cut-in, phần 2, lô 26

Nghĩa các cột:

- `t`: t (s)
- `v_chen`: v xe chen
- `v_bichen`: v xe bị chen
- `truoc`: xe chen trước đầu xe bị chen (m)
- `lech`: lệch ngang khỏi đường đi xe bị chen (m)
- `goc`: lệch hướng (độ)
- `lan_chen`: làn xe chen
- `lan_bichen`: làn xe bị chen
- `ngang_chen`: xe chen dịch ngang so với làn (m)
- `ngang_bichen`: xe bị chen dịch ngang so với làn (m)

## CI-66978137-2

Khoảng nên xem trước 8.4–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.0,5.8,48.5,3.2,1,A,E,0.0,0.0
1.0,0.0,5.6,43.6,3.2,1,A,E,-0.0,-0.1
2.0,0.0,4.9,38.4,3.2,1,A,E,-0.0,-0.3
3.0,0.0,5.1,33.2,3.2,1,A,E,-0.0,-0.5
4.0,0.0,4.8,29.0,3.2,1,A,E,-0.0,-0.6
5.0,8.0,4.6,29.3,3.4,2,A,E,-0.0,-0.7
5.5,5.4,5.2,28.7,3.4,2,A,E,-0.0,-0.8
6.0,6.6,6.4,28.8,3.3,1,B,E,-0.2,-0.8
6.5,7.5,7.7,28.9,3.3,1,B,E,-0.2,-0.8
7.0,8.3,8.0,29.2,3.2,1,B,E,-0.2,-0.8
7.5,9.2,8.2,29.6,3.1,1,B,E,-0.1,-0.8
8.0,10.1,8.7,30.3,2.9,3,B,F,0.1,-0.8
8.5*,10.9,9.4,30.9,2.6,3,B,F,0.2,-0.9
9.0*,11.4,10.3,31.6,2.3,3,B,F,0.3,-1.0
9.5*,12.1,10.9,32.3,2.0,3,B,F,0.5,-1.2
10.0*,12.5,11.3,32.9,1.5,4,C,G,0.4,-1.2
10.5*,12.5,11.3,33.3,1.1,4,D,G,0.4,-1.1
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; E nối thẳng sang F; F nối thẳng sang G; A kề bên trái F; B kề bên trái G; G nằm trong giao lộ.

## CI-66978137-3

Khoảng nên xem trước 9.0–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: motorcyclist.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.0,8.1,37.6,3.5,1,A,E,0.0,0.0
1.0,0.0,7.6,31.0,3.5,1,A,F,-0.0,1.0
2.0,0.0,7.0,24.5,3.5,1,A,F,-0.0,1.4
3.0,4.2,6.3,21.1,3.4,0,B,F,-0.1,1.5
4.0,4.2,5.5,17.3,3.2,1,B,G,-0.2,1.1
5.0,6.4,6.5,17.1,3.1,1,B,G,-0.2,1.6
6.0,8.0,7.5,17.9,3.0,2,B,G,-0.1,1.9
6.5,8.8,7.8,18.5,2.9,3,B,H,-0.1,1.9
7.0,9.3,8.1,19.3,2.7,3,B,H,-0.0,2.0
7.5,9.8,8.4,20.0,2.6,2,B,H,0.1,2.0
8.0,10.4,8.7,20.9,2.5,1,C,H,0.1,2.0
8.5,10.6,8.9,21.8,2.3,3,C,H,0.1,2.1
9.0*,11.1,9.1,22.9,2.1,2,D,H,0.1,2.2
9.5*,11.5,9.3,24.0,1.8,2,D,H,0.1,2.4
10.0*,11.9,9.7,25.1,1.6,2,D,H,0.1,2.6
10.5*,12.2,9.9,26.2,1.2,2,D,I,0.1,2.7
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; F kề bên trái E; F nối thẳng sang G; G nối thẳng sang H; A kề bên trái G; H nối thẳng sang I; B kề bên trái H; H nằm trong giao lộ; C kề bên trái I.
