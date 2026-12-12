# Cut-in, phần 4, lô 14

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

## CI-b7302562-2

Khoảng nên xem trước 5.1–8.1 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,7.5,8.1,8.2,4.2,1,A,H,0.0,0.0
1.0,7.4,8.3,7.4,4.3,1,B,I,0.1,-0.1
2.0,8.1,8.8,6.6,4.4,1,B,J,0.1,-0.1
2.5,8.7,9.1,6.5,4.4,0,C,J,0.1,-0.2
3.0,9.2,9.0,6.6,4.2,1,C,J,0.2,-0.2
3.5,9.3,8.8,6.7,4.0,2,C,K,0.2,-0.2
4.0,9.1,8.7,6.8,3.8,4,C,K,0.2,-0.1
4.5,9.1,8.6,6.9,3.5,6,C,K,0.1,0.1
5.0,8.9,8.5,7.1,3.2,5,D,K,0.6,0.3
5.5*,8.9,8.6,7.4,2.8,5,E,K,0.8,0.5
6.0*,8.9,8.5,7.6,2.3,6,E,K,0.7,0.7
6.5*,8.8,8.2,7.8,1.7,7,E,K,0.6,0.9
7.0*,8.5,7.8,8.0,1.3,7,E,L,0.5,1.1
7.5*,8.3,7.5,8.4,1.1,4,E,L,0.6,1.5
8.0*,8.1,7.2,8.8,0.9,3,E,E,0.6,1.9
8.5,7.9,7.1,9.3,0.8,2,F,E,0.6,2.2
9.0,7.9,6.9,9.9,0.8,3,F,E,0.7,2.5
9.5,7.8,6.7,10.5,0.8,2,F,E,0.8,2.7
10.0,8.0,6.7,11.2,0.7,2,F,E,0.8,2.8
10.5,8.7,6.9,12.1,0.5,3,G,F,0.7,2.9
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; C nối thẳng sang E; C nằm trong giao lộ; D nối thẳng sang E; D nằm trong giao lộ; E nối thẳng sang F; F nối thẳng sang G; H nối thẳng sang I; I nối thẳng sang J; A kề bên trái I; J nối thẳng sang K; B kề bên trái J; K nối thẳng sang L; C kề bên trái K; K nằm trong giao lộ; E kề bên trái L.

## CI-b7302562-3

Khoảng nên xem trước 6.7–9.7 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,8.1,11.4,24.6,-3.5,0,A,H,0.0,0.0
1.0,8.3,11.4,21.9,-3.5,0,B,H,-0.1,-0.0
2.0,8.8,11.2,19.3,-3.6,0,C,I,-0.1,-0.0
3.0,9.0,10.7,17.3,-3.6,1,C,I,-0.2,0.0
4.0,8.7,10.0,15.8,-3.4,2,D,J,-0.1,0.0
4.5,8.6,9.9,15.2,-3.3,2,D,K,0.1,0.0
5.0,8.5,10.1,14.5,-3.1,2,D,K,0.3,-0.0
5.5,8.6,10.4,13.7,-2.9,2,D,L,0.5,-0.1
6.0,8.5,10.6,12.6,-2.6,2,D,L,0.7,-0.0
6.5,8.2,10.7,11.4,-2.4,3,D,L,0.9,0.0
7.0*,7.8,10.7,10.0,-2.1,3,E,L,1.1,0.0
7.5*,7.5,10.4,8.5,-1.8,3,E,L,1.5,0.0
8.0*,7.2,9.7,7.2,-1.4,4,F,L,1.9,-0.0
8.5*,7.1,8.7,6.2,-1.1,4,F,F,2.2,-0.0
9.0*,6.9,7.8,5.5,-0.8,3,F,F,2.5,0.0
9.5*,6.7,7.1,5.2,-0.6,2,F,F,2.7,0.0
10.0,6.7,6.6,5.3,-0.4,2,F,F,2.8,0.0
10.5,6.9,5.8,5.7,-0.3,2,G,F,2.9,0.0
```

Quan hệ làn: A nối thẳng sang B; I kề bên trái A; B nối thẳng sang C; J kề bên trái B; C nối thẳng sang D; K kề bên trái C; D nối thẳng sang E; L kề bên trái D; D nằm trong giao lộ; F kề bên trái E; F nối thẳng sang G; H nối thẳng sang I; I nối thẳng sang J; J nối thẳng sang K; K nối thẳng sang L; L nối thẳng sang F; L nằm trong giao lộ.

## CI-b7302562-4

Khoảng nên xem trước 7.0–10.0 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,8.1,8.7,44.7,-3.5,1,A,H,0.0,0.0
1.0,8.3,9.4,43.9,-3.7,1,B,I,-0.1,0.0
2.0,8.8,9.9,42.9,-3.8,0,C,J,-0.1,-0.0
3.0,9.0,10.3,41.5,-3.8,0,C,J,-0.2,-0.0
4.0,8.7,10.3,40.2,-3.9,1,D,K,-0.1,0.1
4.5,8.6,10.1,39.5,-3.8,2,D,K,0.1,0.1
5.0,8.5,10.2,38.8,-3.6,2,D,K,0.3,0.1
5.5,8.6,10.1,38.0,-3.4,3,D,K,0.5,0.2
6.0,8.5,10.1,37.3,-3.1,3,D,L,0.7,0.2
6.5,8.2,10.0,36.3,-2.8,3,D,L,0.9,0.2
7.0*,7.8,10.3,35.1,-2.6,3,E,M,1.1,0.2
7.5*,7.5,10.5,33.6,-2.3,3,E,M,1.5,0.3
8.0*,7.2,10.8,31.9,-2.0,3,F,N,1.9,0.3
8.5*,7.1,10.8,30.0,-1.7,3,F,N,2.2,0.5
9.0*,6.9,10.8,28.0,-1.5,2,F,N,2.5,0.6
9.5*,6.7,10.6,26.1,-1.3,1,F,N,2.7,0.5
10.0*,6.7,10.2,24.5,-1.3,1,F,N,2.8,0.5
10.5,6.9,9.4,23.2,-1.3,1,G,O,2.9,0.4
```

Quan hệ làn: A nối thẳng sang B; K kề bên trái A; B nối thẳng sang C; L kề bên trái B; C nối thẳng sang D; M kề bên trái C; D nối thẳng sang E; N kề bên trái D; D nằm trong giao lộ; F kề bên trái E; F nối thẳng sang G; H nối thẳng sang I; I nối thẳng sang J; J nối thẳng sang K; K nối thẳng sang L; L nối thẳng sang M; M nối thẳng sang N; N nối thẳng sang F; N nằm trong giao lộ; O nối thẳng sang F; O nằm trong giao lộ.

## CI-b7587435-1

Khoảng nên xem trước 3.6–6.6 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,11.3,0.0,0.0,39.8,82,A,E,0.0,0.0
1.0,10.4,0.2,0.0,30.6,80,A,E,0.0,-0.1
1.5,10.2,0.1,0.0,25.7,77,A,F,-0.0,-0.1
2.0,9.6,0.1,0.0,20.8,76,A,F,-0.1,-0.1
2.5,9.4,0.0,0.0,16.2,72,A,F,-0.1,-0.1
3.0,8.8,0.0,0.2,12.0,70,A,F,-0.2,-0.0
3.5,7.8,0.1,0.7,8.3,69,B,F,-0.5,0.0
4.0*,6.7,0.1,1.3,5.1,62,B,F,-0.9,0.1
4.5*,6.1,0.1,1.6,2.4,55,B,F,-1.3,0.0
5.0*,5.5,2.4,2.0,0.7,25,B,F,-1.6,0.2
5.5*,4.8,2.4,3.3,0.2,2,B,F,-1.9,0.3
6.0*,4.4,0.9,5.2,0.0,8,B,F,-2.1,0.3
6.5*,4.2,1.3,6.9,-0.1,5,C,F,-1.8,0.3
7.0,3.9,1.9,8.0,-0.2,5,C,F,-1.5,0.3
7.5,3.0,2.3,8.1,-0.3,5,C,F,-1.2,0.6
8.0,2.8,1.8,8.2,-0.5,6,C,F,-1.0,1.0
8.5,3.3,1.8,8.5,-0.7,8,C,F,-0.8,1.1
9.0,4.1,2.1,9.3,-1.0,9,D,F,-0.6,0.9
9.5,4.7,2.4,11.0,-1.5,8,D,F,-0.9,0.8
10.0,6.0,2.1,12.9,-1.9,6,D,F,-1.1,0.5
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; E nằm trong giao lộ; F nối thẳng sang C; F nằm trong giao lộ.

## CI-b75deae6-1

Khoảng nên xem trước 1.5–4.5 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,5.1,5.2,18.0,-2.7,18,A,F,0.0,0.0
0.5,5.0,5.4,17.7,-2.9,7,A,F,-0.3,0.1
1.0,6.3,6.8,18.5,-2.9,2,A,F,-0.4,0.5
1.5*,8.1,7.9,19.5,-2.6,1,A,F,-0.1,0.6
2.0*,8.8,8.3,20.6,-2.3,0,B,F,0.2,0.6
2.5*,10.1,8.5,21.9,-2.0,1,B,F,0.4,0.5
3.0*,10.4,8.8,22.5,-1.6,1,C,F,0.7,0.5
3.5*,9.7,9.2,22.2,-1.3,1,C,F,0.9,0.5
4.0*,9.0,9.4,22.4,-1.0,1,D,G,1.2,0.9
4.5*,9.2,9.4,22.9,-0.8,1,E,G,1.5,1.0
5.0,9.4,9.4,23.5,-0.5,0,E,C,1.7,1.0
5.5,10.2,9.4,24.5,-0.5,0,E,C,1.8,1.0
6.0,11.0,9.4,25.6,-0.4,1,-,C,1.9,0.9
6.5,11.2,9.5,26.7,-0.3,2,-,D,2.2,0.8
7.0,11.7,9.6,27.6,-0.3,4,-,D,2.6,0.8
7.5,11.3,9.7,28.2,-0.4,3,-,E,3.1,0.8
8.0,10.5,9.7,28.7,-0.3,1,-,E,3.8,0.8
9.0,11.6,9.7,31.0,-0.1,1,-,-,5.2,0.9
10.0,11.5,9.9,32.9,-0.5,4,-,-,5.9,1.3
```

Quan hệ làn: A nối thẳng sang B; F kề bên trái A; A nằm trong giao lộ; C kề bên trái B; C nối thẳng sang D; D nối thẳng sang E; F nối thẳng sang C; F nằm trong giao lộ; G nối thẳng sang C; G nằm trong giao lộ.

## CI-b7695ea5-1

Khoảng nên xem trước 4.6–7.6 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,10.9,10.2,8.6,0.6,1,A,A,0.0,0.0
1.0,12.0,10.3,9.9,0.4,3,B,A,-0.2,-0.0
2.0,12.1,10.5,11.4,1.1,7,C,A,-0.4,0.1
2.5,11.1,10.2,11.8,1.7,8,D,B,-0.4,-0.1
3.0,10.5,10.0,12.1,2.2,6,E,B,-0.4,-0.3
3.5,9.9,9.8,12.4,2.4,4,E,C,-0.7,-0.8
4.0,10.0,10.1,12.9,2.4,0,E,D,-1.1,-1.4
4.5,10.3,9.8,13.1,2.3,4,F,K,-1.4,-1.9
5.0*,9.5,9.4,13.5,2.0,4,F,L,-1.7,-2.2
5.5*,10.9,9.2,14.5,1.5,3,G,L,-2.3,-2.6
6.0*,12.0,9.6,15.6,1.0,2,G,L,-2.8,-2.9
6.5*,12.5,9.3,16.6,0.6,0,G,G,-3.2,-3.1
7.0*,12.5,9.8,17.9,0.2,1,G,G,-3.5,-3.1
7.5*,12.6,10.2,19.1,0.2,3,G,G,-3.7,-3.2
8.0,12.7,10.7,20.1,0.2,2,H,G,-3.7,-3.2
8.5,12.5,11.0,20.9,0.2,1,H,G,-3.8,-3.2
9.0,12.4,11.1,21.9,0.0,1,H,G,-3.9,-3.2
9.5,12.4,11.5,23.3,-0.1,1,H,G,-3.9,-3.2
10.0,12.4,11.5,23.4,-0.2,0,I,H,-4.0,-3.3
10.5,12.4,11.7,22.7,-0.3,0,J,H,-4.1,-3.4
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang F; G nối thẳng sang H; F kề bên trái G; H nối thẳng sang J; H nằm trong giao lộ; I nối thẳng sang J; I nằm trong giao lộ; K nối thẳng sang L; D kề bên trái K; L nối thẳng sang G; E kề bên trái L.

## CI-b77aef3c-1

Khoảng nên xem trước 6.1–9.1 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,13.1,14.4,16.2,3.1,0,A,F,0.0,0.0
1.0,13.8,14.1,18.2,3.2,0,B,F,0.1,-0.2
2.0,13.7,13.8,17.9,3.3,1,C,G,0.3,-0.2
3.0,13.5,13.8,17.7,3.2,0,D,H,0.2,-0.2
3.5,12.9,13.8,17.8,3.1,1,D,H,0.2,-0.2
4.0,13.2,13.6,17.7,3.1,1,D,E,0.2,-0.1
4.5,13.5,13.4,17.5,3.0,1,D,E,0.1,-0.1
5.0,13.4,13.2,17.2,2.8,1,D,E,-0.0,-0.1
5.5,12.7,12.8,17.0,2.6,1,D,E,-0.2,-0.1
6.0,12.5,12.7,17.3,2.3,2,D,E,-0.5,-0.1
6.5*,12.6,12.5,17.4,1.9,1,D,E,-0.9,-0.0
7.0*,12.1,12.2,16.6,1.6,1,E,E,-1.2,0.0
7.5*,11.8,11.9,16.1,1.3,2,E,E,-1.6,0.0
8.0*,10.5,11.4,16.1,0.9,2,E,E,-1.9,0.1
8.5*,10.3,11.0,15.5,0.8,0,E,E,-2.1,0.1
9.0*,10.0,10.8,14.9,0.7,1,E,E,-2.2,0.0
9.5,9.7,10.4,14.7,0.6,1,E,E,-2.4,-0.0
10.0,8.8,10.1,14.2,0.4,1,E,E,-2.5,0.0
10.5,8.1,9.8,13.0,0.2,0,E,E,-2.7,-0.0
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang D; D kề bên trái E; F nối thẳng sang G; A kề bên trái F; F nằm trong giao lộ; G nối thẳng sang H; B kề bên trái G; H nối thẳng sang E; C kề bên trái H.

## CI-b7bbcfab-1

Khoảng nên xem trước 1.5–4.5 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,7.6,6.1,5.4,3.3,9,A,G,0.0,0.0
0.5,7.8,6.2,6.1,2.9,7,A,G,-0.1,0.1
1.0,7.9,6.3,6.9,2.4,6,B,H,-0.2,0.1
1.5*,7.7,6.9,7.3,2.0,3,C,H,-0.3,0.0
2.0*,7.6,7.5,7.4,1.7,0,D,H,-0.5,-0.0
2.5*,7.6,7.8,7.4,1.5,0,D,H,-0.9,-0.1
3.0*,7.5,7.7,7.4,1.2,0,D,D,-1.2,-0.2
3.5*,7.4,7.7,7.1,1.1,1,E,D,-1.4,-0.3
4.0*,7.4,8.1,6.9,1.0,1,E,D,-1.5,-0.5
4.5*,7.6,7.9,7.2,0.8,1,E,D,-1.5,-0.6
5.0,7.9,7.1,8.0,0.7,1,E,E,-1.6,-0.7
5.5,8.2,6.7,8.8,0.5,0,E,E,-1.7,-0.7
6.0,8.0,6.8,9.0,0.5,1,E,E,-1.8,-0.6
6.5,7.4,6.8,9.4,0.5,1,E,E,-1.8,-0.5
7.0,6.6,6.9,9.7,0.4,3,E,E,-1.8,-0.4
7.5,5.6,7.2,9.2,0.3,0,F,E,-1.8,-0.4
8.0,4.7,6.7,8.5,0.3,0,F,E,-1.9,-0.5
9.0,3.8,3.3,8.5,0.2,1,F,E,-1.9,-0.5
10.0,3.6,2.4,8.2,0.1,1,F,F,-2.0,-0.3
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; D nối thẳng sang E; C kề bên trái D; E nối thẳng sang F; E nằm trong giao lộ; G nối thẳng sang H.

## CI-b7bd422f-1

Khoảng nên xem trước 4.9–7.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.1,0.4,0.0,3.5,3,A,I,0.0,0.0
1.0,1.9,2.1,1.6,3.4,2,B,I,-0.1,-0.0
2.0,7.1,3.7,3.9,3.3,2,B,I,-0.2,-0.0
2.5,7.4,4.4,5.7,3.4,1,B,J,-0.1,-0.0
3.0,9.3,5.1,8.0,3.4,1,B,J,-0.1,-0.0
3.5,10.7,5.6,10.5,3.3,2,B,J,-0.1,0.0
4.0,12.0,6.6,13.1,3.2,3,B,J,-0.2,-0.0
4.5,12.8,7.6,15.9,3.0,3,B,J,-0.4,0.0
5.0*,14.0,8.6,18.6,2.7,4,B,J,-0.7,0.0
5.5*,14.4,9.4,21.1,2.4,5,C,J,-0.9,0.0
6.0*,15.0,10.3,23.6,2.0,4,C,J,-1.1,0.0
6.5*,16.0,11.0,26.0,1.6,4,C,J,-1.5,0.0
7.0*,16.6,11.8,28.3,1.1,4,D,J,-2.0,0.0
7.5*,17.0,12.5,30.7,0.8,2,D,J,-2.4,0.0
8.0,17.4,13.0,32.8,0.7,1,E,K,-2.4,0.0
8.5,17.6,13.5,34.9,0.6,0,F,K,-2.4,0.0
9.0,18.1,13.9,37.1,0.6,1,G,K,-2.7,0.0
9.5,18.4,14.2,39.3,0.7,1,G,D,-2.9,-0.0
10.0,19.0,14.4,41.4,0.9,2,H,D,-3.0,-0.0
10.5,18.9,14.7,43.5,1.1,2,H,E,-3.0,-0.1
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; D nối thẳng sang E; E nối thẳng sang F; F nối thẳng sang G; G nối thẳng sang H; H nằm trong giao lộ; I nối thẳng sang J; A kề bên trái I; J nối thẳng sang K; B kề bên trái J; J nằm trong giao lộ; K nối thẳng sang D; C kề bên trái K.

## CI-b7d3852a-1

Khoảng nên xem trước 1.8–4.8 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,3.1,2.6,10.9,3.2,2,A,B,0.0,0.0
0.5,3.7,2.6,10.6,3.2,3,A,B,-0.1,0.0
1.0,3.4,3.1,10.2,2.7,4,A,B,-0.5,0.0
1.5,3.8,3.9,10.6,2.0,5,A,B,-1.2,0.1
2.0*,4.6,4.5,11.2,1.5,3,B,B,-1.7,0.1
2.5*,4.8,4.6,11.3,1.2,1,B,B,-2.0,0.1
3.0*,4.5,5.0,11.0,0.9,0,B,B,-2.3,0.1
3.5*,4.7,5.7,10.6,0.7,0,B,B,-2.5,0.0
4.0*,5.8,5.8,10.8,0.5,0,C,B,-2.7,0.0
4.5*,6.8,5.3,11.5,0.4,1,C,B,-2.9,0.1
5.0,7.3,5.1,12.5,0.2,2,C,B,-3.0,0.0
5.5,8.4,5.3,14.0,0.1,2,C,B,-3.1,0.0
6.0,9.4,5.8,15.8,-0.1,3,D,B,-3.2,0.0
6.5,10.1,5.9,17.7,-0.3,3,D,C,-3.2,0.0
7.0,9.2,5.8,19.3,-0.4,3,D,C,-3.3,0.0
7.5,9.5,6.1,21.0,-0.4,0,D,C,-3.3,0.0
8.0,10.1,6.4,22.8,-0.3,0,E,C,-3.3,0.1
9.0,10.4,7.5,25.9,0.3,3,E,C,-3.0,0.2
10.0,9.8,7.9,28.0,1.7,5,F,D,-2.0,0.3
```

Quan hệ làn: B nối thẳng sang C; A kề bên trái B; C nối thẳng sang D; C nằm trong giao lộ; E nối thẳng sang F.

## CI-b7e2a63d-1

Khoảng nên xem trước 8.2–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,8.4,8.8,13.3,3.7,1,A,I,0.0,0.0
1.0,8.7,10.3,12.3,3.6,3,B,J,-0.0,-0.0
2.0,9.1,11.8,10.1,3.5,3,B,J,-0.1,-0.0
3.0,9.7,12.6,7.4,3.4,4,B,K,-0.1,-0.1
4.0,9.9,13.4,4.4,3.2,3,B,K,-0.1,-0.0
5.0,10.4,13.9,1.3,2.9,3,C,K,-0.6,0.3
5.5,10.5,13.7,0.0,2.9,4,D,E,-1.3,-0.0
6.0,11.0,12.7,0.0,3.0,4,-,L,-2.4,-0.3
6.5,11.1,11.5,0.0,3.0,3,E,L,-3.1,-0.4
7.0,11.0,10.2,0.0,2.9,1,E,L,-3.7,-0.4
7.5,10.9,9.1,0.0,2.9,1,E,L,-4.3,-0.4
8.0,11.0,8.3,0.3,2.8,0,F,L,-4.5,-0.4
8.5*,11.1,8.0,1.9,2.6,1,F,M,-4.6,-0.4
9.0*,11.3,8.0,3.6,2.3,2,F,M,-4.6,-0.3
9.5*,11.5,8.1,5.3,1.8,1,G,M,-4.7,-0.1
10.0*,11.4,8.4,6.8,1.3,2,H,M,-4.8,0.1
10.5*,11.2,8.6,8.2,0.6,3,H,N,-4.7,0.5
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nối thẳng sang D; C nằm trong giao lộ; D nằm trong giao lộ; E nối thẳng sang F; E nằm trong giao lộ; F nối thẳng sang G; G nối thẳng sang H; I nối thẳng sang J; J nối thẳng sang K; A kề bên trái J; K nối thẳng sang E; K nối thẳng sang L; B kề bên trái K; L nối thẳng sang M; L nằm trong giao lộ; M nối thẳng sang N; F kề bên trái M; G kề bên trái N.

## CI-b7e2a63d-2

Khoảng nên xem trước 8.3–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,8.4,6.2,31.0,3.5,0,A,I,0.0,0.0
1.0,8.7,7.5,32.2,3.4,2,B,I,-0.0,-0.2
2.0,9.1,8.7,32.9,3.3,4,B,J,-0.1,-0.3
3.0,9.7,9.9,33.0,3.3,5,B,K,-0.1,-0.2
4.0,9.9,11.1,32.2,3.3,5,B,L,-0.1,-0.2
5.0,10.4,11.9,31.0,3.4,4,C,M,-0.6,-0.2
5.5,10.5,12.0,30.3,3.5,5,D,M,-1.3,-0.2
6.0,11.0,12.3,29.6,3.6,3,-,M,-2.4,-0.2
6.5,11.1,12.6,28.8,3.5,2,E,M,-3.1,-0.2
7.0,11.0,12.6,27.9,3.3,1,E,M,-3.7,-0.3
7.5,10.9,12.8,26.9,3.3,1,E,N,-4.3,-0.3
8.0,11.0,12.9,25.9,3.2,1,F,N,-4.5,-0.3
8.5*,11.1,12.8,25.3,3.0,4,F,N,-4.6,-0.3
9.0*,11.3,12.7,24.5,2.5,3,F,N,-4.6,-0.3
9.5*,11.5,12.4,24.0,2.0,2,G,N,-4.7,-0.2
10.0*,11.4,11.7,23.8,1.4,1,H,N,-4.8,-0.1
10.5*,11.2,11.2,23.8,0.8,2,H,O,-4.7,-0.1
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nối thẳng sang D; C nằm trong giao lộ; D nằm trong giao lộ; E nối thẳng sang F; E nằm trong giao lộ; F nối thẳng sang G; G nối thẳng sang H; I nối thẳng sang J; J nối thẳng sang K; K nối thẳng sang L; L nối thẳng sang M; A kề bên trái L; M nối thẳng sang E; M nối thẳng sang N; B kề bên trái M; N nối thẳng sang O; N nằm trong giao lộ; F kề bên trái O.

## CI-b7ea64bf-1

Khoảng nên xem trước 8.2–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,7.2,5.5,-2.1,4.9,19,A,J,0.0,0.0
1.0,6.2,5.8,-1.3,4.0,5,B,J,0.1,-0.0
2.0,6.0,5.9,-0.3,4.0,1,B,J,-0.0,0.6
3.0,7.1,6.5,-0.0,4.4,5,C,K,0.3,0.1
4.0,10.0,7.9,0.0,3.7,2,C,K,0.0,-0.1
5.0,13.5,9.3,0.5,3.0,5,D,L,-0.7,-0.1
5.5,13.3,9.9,2.3,2.9,3,E,L,-0.6,-0.1
6.0,13.7,10.0,4.3,2.9,3,E,M,-0.6,-0.0
6.5,14.5,10.0,6.4,2.7,5,E,M,-0.9,-0.0
7.0,14.4,10.3,8.1,2.4,5,F,M,-1.4,-0.0
7.5,13.4,10.5,9.6,2.2,4,G,M,-2.1,-0.1
8.0,12.7,10.6,10.7,2.1,3,H,G,-2.8,-0.3
8.5*,12.4,10.6,11.8,2.0,2,H,G,-3.5,-0.5
9.0*,12.5,10.6,12.8,2.0,2,H,G,-4.1,-1.0
9.5*,12.2,10.4,13.8,1.8,2,H,H,-4.9,-1.4
10.0*,12.1,10.3,14.7,1.6,2,I,H,-5.6,-2.0
10.5*,11.9,10.4,15.6,1.6,1,I,N,-6.1,-2.5
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang F; G nối thẳng sang H; F kề bên trái G; J nối thẳng sang K; B kề bên trái J; J nằm trong giao lộ; K nối thẳng sang L; C kề bên trái K; L nối thẳng sang M; D kề bên trái L; M nối thẳng sang G; E kề bên trái M; H kề bên trái N.

## CI-b7ea64bf-2

Khoảng nên xem trước 9.0–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,5.5,4.5,9.7,-0.3,0,A,H,0.0,0.0
1.0,5.8,4.4,10.8,-0.4,1,A,I,-0.0,-0.1
2.0,5.9,5.3,11.4,-0.4,2,A,A,0.6,-0.1
3.0,6.5,5.9,11.7,0.2,8,B,A,0.1,-0.0
4.0,7.9,5.6,13.2,1.2,7,B,A,-0.1,0.1
5.0,9.3,6.3,15.6,2.3,7,C,B,-0.1,1.0
6.0,10.0,7.4,18.2,3.3,4,D,B,-0.0,-1.0
6.5,10.0,7.9,19.4,3.6,2,D,B,-0.0,-1.6
7.0,10.3,8.3,20.3,3.8,1,D,B,-0.0,-2.1
7.5,10.5,8.9,21.2,3.8,0,D,J,-0.1,-2.8
8.0,10.6,9.4,21.9,3.7,2,E,J,-0.3,-3.7
8.5,10.6,9.7,22.3,3.5,3,E,K,-0.5,-4.4
9.0*,10.6,10.1,22.6,3.1,5,E,K,-1.0,-4.7
9.5*,10.4,10.3,22.6,2.6,5,F,K,-1.4,-4.9
10.0*,10.3,10.4,22.7,2.1,5,F,K,-2.0,-5.0
10.5*,10.4,10.3,22.8,1.6,5,G,L,-2.5,-5.1
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang F; F kề bên trái G; H nối thẳng sang I; I nối thẳng sang A; J nối thẳng sang K; C kề bên trái J; K nối thẳng sang L; D kề bên trái K; L nối thẳng sang G; E kề bên trái L.

## CI-b7f77ec4-1

Khoảng nên xem trước 6.9–9.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.4,16.8,51.6,3.7,0,A,I,0.0,0.0
1.0,13.4,16.9,48.6,3.6,0,B,I,-0.0,0.0
2.0,13.4,17.0,44.9,3.6,0,B,I,-0.0,-0.1
3.0,13.4,17.2,41.1,3.4,1,C,J,-0.0,-0.0
4.0,13.4,17.4,37.1,3.1,1,C,K,0.0,-0.0
4.5,13.4,17.5,35.1,3.0,1,C,K,0.0,0.1
5.0,13.4,17.5,32.9,2.9,1,D,L,0.0,0.2
5.5,13.3,17.8,30.8,2.8,1,D,L,0.0,0.2
6.0,13.4,17.6,28.6,2.7,1,E,L,0.0,0.4
6.5,13.4,17.8,26.3,2.6,1,E,L,0.0,0.7
7.0*,13.2,18.0,23.8,2.5,1,E,L,0.0,0.9
7.5*,12.8,18.2,21.2,2.3,2,F,M,0.0,1.1
8.0*,12.6,17.6,18.7,2.0,4,F,M,0.1,1.4
8.5*,12.3,16.8,16.5,1.5,6,F,M,0.1,1.6
9.0*,12.0,15.7,14.6,0.7,8,G,N,0.0,1.8
9.5*,11.6,14.5,13.1,-0.1,7,G,N,0.0,2.2
10.0,11.0,13.5,11.9,-0.8,7,H,G,0.0,2.8
10.5,10.4,12.6,10.8,-1.4,7,H,G,0.0,3.6
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang F; F nối thẳng sang G; G nối thẳng sang H; I nối thẳng sang J; J nối thẳng sang K; A kề bên trái J; K nối thẳng sang L; B kề bên trái K; K nằm trong giao lộ; C kề bên trái L; M nối thẳng sang N; E kề bên trái M; F kề bên trái N.

## CI-b7f77ec4-2

Khoảng nên xem trước 8.3–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,16.8,12.7,-22.8,-3.7,0,A,H,0.0,0.0
1.0,16.9,12.4,-19.1,-3.6,0,A,H,0.0,0.0
2.0,17.0,12.4,-14.5,-3.6,0,A,I,-0.1,0.1
3.0,17.2,12.6,-9.9,-3.6,0,B,J,-0.0,0.1
4.0,17.4,12.7,-5.3,-3.7,0,C,J,-0.0,0.1
5.0,17.5,12.9,-0.5,-3.6,0,D,K,0.2,0.2
5.5,17.8,12.7,-0.0,-3.5,1,D,K,0.2,0.2
6.0,17.6,12.6,-0.0,-3.4,1,D,K,0.4,0.2
6.5,17.8,12.5,0.0,-3.2,1,D,K,0.7,0.2
7.0,18.0,12.3,0.8,-3.0,1,D,K,0.9,0.2
7.5,18.2,12.5,3.6,-2.7,2,E,L,1.1,0.2
8.0,17.6,12.7,6.1,-2.5,1,E,L,1.4,0.1
8.5*,16.8,12.6,8.2,-2.4,1,E,M,1.6,0.0
9.0*,15.7,12.7,9.7,-2.3,1,F,M,1.8,0.0
9.5*,14.5,12.6,10.8,-2.0,3,F,M,2.2,0.0
10.0*,13.5,11.8,11.6,-1.4,5,G,M,2.8,0.1
10.5*,12.6,11.0,12.6,-0.6,6,G,N,3.6,0.2
```

Quan hệ làn: A nối thẳng sang B; H kề bên trái A; B nối thẳng sang C; I kề bên trái B; C nối thẳng sang D; J kề bên trái C; C nằm trong giao lộ; K kề bên trái D; E nối thẳng sang F; M kề bên trái E; N kề bên trái F; H nối thẳng sang I; I nối thẳng sang J; J nối thẳng sang K; J nằm trong giao lộ; K nối thẳng sang L; L nối thẳng sang M; M nối thẳng sang N; N nối thẳng sang G.

## CI-b83c34eb-1

Khoảng nên xem trước 7.9–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.0,0.0,0.0,3.4,1,A,E,0.0,0.0
1.0,0.0,0.0,0.0,3.4,1,A,E,-0.0,0.0
2.0,0.0,0.0,0.0,3.4,1,A,E,-0.0,-0.0
3.0,0.0,0.0,0.0,3.4,1,A,E,-0.0,0.0
4.0,2.7,0.1,0.0,3.4,2,B,E,0.0,0.0
5.0,6.4,2.9,1.8,3.6,0,B,E,0.1,0.0
5.5,6.6,3.2,3.8,3.6,0,B,E,0.1,0.1
6.0,7.6,3.7,5.9,3.5,1,B,F,0.0,0.1
6.5,9.3,5.0,8.2,3.3,1,B,F,-0.1,0.0
7.0,10.5,5.9,10.5,3.3,0,B,F,-0.2,-0.0
7.5,11.8,6.8,13.1,3.2,1,B,F,-0.3,-0.0
8.0*,12.5,7.3,15.8,3.0,2,B,F,-0.5,-0.0
8.5*,13.3,7.8,18.7,2.7,3,C,F,-0.8,-0.0
9.0*,14.5,8.5,21.8,2.1,3,C,F,-1.1,-0.1
9.5*,15.3,8.7,25.0,1.6,3,D,F,-1.5,-0.2
10.0*,15.9,9.3,28.2,1.0,4,D,F,-2.0,-0.3
10.5*,16.3,10.1,31.3,0.4,3,D,G,-2.4,-0.3
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; E nối thẳng sang F; A kề bên trái E; F nối thẳng sang G; B kề bên trái F; F nằm trong giao lộ; G nối thẳng sang D; C kề bên trái G.

## CI-b83f058e-1

Khoảng nên xem trước 0.0–2.8 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0*,8.3,6.7,2.9,2.3,6,A,E,0.0,0.0
0.5*,8.7,6.8,3.3,2.1,5,A,E,0.0,0.2
1.0*,8.4,7.0,4.1,1.7,4,A,F,0.1,0.5
1.5*,8.1,7.1,4.9,1.4,6,A,F,0.1,0.8
2.0*,8.1,7.4,5.3,1.0,5,A,F,0.1,1.2
2.5*,7.9,7.8,5.4,0.8,4,A,A,0.2,1.5
3.0,7.9,7.8,5.7,0.7,3,B,A,0.2,1.8
3.5,8.2,7.6,6.2,0.6,1,B,A,0.3,2.1
4.0,8.7,7.4,6.8,0.6,1,B,B,0.3,2.4
4.5,8.9,7.5,7.4,0.5,2,B,B,0.3,2.5
5.0,9.1,7.8,8.0,0.4,2,B,B,0.3,2.7
5.5,9.2,7.9,8.5,0.5,0,B,B,0.4,2.7
6.0,8.8,8.2,8.8,0.4,0,B,B,0.4,2.8
7.0,8.0,8.9,8.4,0.4,1,C,B,0.4,2.9
8.0,7.0,7.9,7.7,0.6,1,C,C,0.4,2.9
9.0,5.4,5.9,7.2,0.6,0,C,C,0.3,2.9
10.0,6.0,4.4,8.1,0.5,1,D,C,0.1,2.7
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; E nối thẳng sang F; A kề bên trái F.

## CI-b87f5b81-1

Khoảng nên xem trước 5.9–8.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.0,8.5,75.8,-14.2,91,A,I,0.0,0.0
1.0,0.1,8.7,68.5,-13.1,91,A,J,0.3,-0.1
2.0,0.1,9.3,59.4,-12.2,91,A,J,0.0,-0.2
3.0,1.5,9.4,50.7,-11.0,90,B,K,-0.4,-0.4
3.5,1.6,9.5,46.2,-10.3,88,B,L,-0.6,-0.4
4.0,1.7,9.8,41.5,-9.4,82,B,L,-0.8,-0.4
4.5,2.7,10.0,36.9,-8.1,73,B,M,-1.0,-0.5
5.0,4.0,10.2,32.7,-6.5,62,B,M,-1.0,-0.5
5.5,4.7,10.2,28.9,-4.9,47,B,N,-0.9,-0.5
6.0*,5.2,10.0,25.8,-3.4,35,B,N,-0.2,-0.5
6.5*,5.9,10.0,23.1,-1.9,27,C,O,0.9,-0.4
7.0*,6.5,9.9,20.8,-0.7,21,D,O,2.1,-0.3
7.5*,7.0,9.7,19.2,0.3,16,D,P,3.1,-0.2
8.0*,7.5,9.3,18.2,1.0,11,E,P,3.9,-0.2
8.5*,7.8,9.2,17.6,1.6,7,E,P,4.4,-0.1
9.0,8.6,8.9,17.3,2.0,4,F,P,4.8,-0.1
9.5,9.1,8.7,17.2,2.2,2,G,D,5.0,-0.1
10.0,9.3,8.7,17.4,2.4,2,H,D,5.2,-0.1
10.5,9.5,8.9,17.7,2.6,2,H,E,5.4,-0.2
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; D kề bên trái C; D nối thẳng sang E; F kề bên trái E; F nối thẳng sang G; I nối thẳng sang J; J nối thẳng sang K; K nối thẳng sang L; L nối thẳng sang M; N nối thẳng sang O; O nối thẳng sang P; P nối thẳng sang D.

## CI-b880500e-1

Khoảng nên xem trước 0.0–2.4 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0*,4.8,10.3,14.2,-2.1,7,A,F,0.0,0.0
0.5*,9.6,10.1,14.5,-1.7,6,B,F,0.4,0.0
1.0*,9.4,9.9,14.3,-1.2,5,B,F,1.0,0.1
1.5*,9.4,9.7,14.0,-0.8,4,B,F,1.4,0.1
2.0*,9.5,9.5,14.0,-0.5,2,C,B,1.7,0.1
2.5,9.5,9.4,14.0,-0.4,1,C,B,1.8,0.1
3.0,9.4,8.7,14.3,-0.4,1,C,B,1.8,0.2
3.5,9.2,8.3,14.7,-0.3,0,D,B,1.8,0.2
4.0,8.9,8.0,15.2,-0.3,1,D,B,1.8,0.2
4.5,8.8,7.6,15.8,-0.3,0,D,C,1.8,0.2
5.0,8.4,7.1,16.5,-0.3,1,D,C,1.8,0.2
6.0,6.0,6.7,16.8,-0.3,2,D,D,1.8,0.2
7.0,3.7,6.2,14.9,-0.5,2,E,D,1.8,0.2
8.0,2.1,4.4,12.7,-0.6,1,E,D,1.8,0.1
9.0,1.0,3.3,10.4,-0.6,1,E,D,1.8,0.1
10.0,0.4,2.5,8.2,-0.6,1,E,D,1.8,0.1
```

Quan hệ làn: B kề bên trái A; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; D nằm trong giao lộ; F nối thẳng sang B.
