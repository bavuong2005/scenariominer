# Cut-in, phần 1, lô 18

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

## CI-20c0ac3c-1

Khoảng nên xem trước 3.5–6.5 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,8.2,6.4,11.9,3.2,0,A,I,0.0,0.0
0.5,8.9,7.0,12.6,3.2,0,A,I,0.0,0.0
1.0,9.6,7.6,13.6,3.3,0,B,I,0.1,0.0
1.5,10.8,8.3,14.7,3.3,1,B,I,0.2,-0.0
2.0,11.4,9.1,15.7,3.2,1,B,I,0.2,-0.1
2.5,11.9,9.4,16.7,3.1,1,C,I,0.2,-0.1
3.0,12.2,9.7,17.9,2.9,2,D,J,0.2,-0.1
3.5*,12.6,10.1,19.3,2.8,2,D,J,0.2,-0.0
4.0*,13.2,10.2,20.7,2.4,3,D,J,0.3,0.1
4.5*,13.7,10.4,22.1,2.0,4,D,K,0.3,0.2
5.0*,13.9,11.0,23.6,1.6,3,E,L,0.4,0.3
5.5*,13.9,11.5,24.8,1.3,3,E,L,0.3,0.5
6.0*,14.0,12.0,25.8,0.9,3,E,L,0.3,0.7
6.5*,14.0,12.5,26.6,0.6,2,E,L,0.3,1.1
7.0,14.1,13.2,27.1,0.4,2,F,M,0.3,1.5
7.5,14.4,13.7,27.6,0.1,2,F,E,0.2,1.9
8.0,14.7,13.4,28.2,-0.1,1,F,E,0.2,2.3
8.5,14.7,13.3,28.8,-0.3,1,F,E,0.2,2.5
9.0,14.7,13.4,29.5,-0.4,1,F,N,0.3,2.8
9.5,14.7,13.3,30.3,-0.6,1,G,F,0.3,3.0
10.0,14.7,12.9,31.4,-0.7,1,H,F,0.3,3.2
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang N; E nằm trong giao lộ; F nối thẳng sang G; G nối thẳng sang H; I nối thẳng sang J; A kề bên trái I; I nằm trong giao lộ; J nối thẳng sang K; B kề bên trái J; K nối thẳng sang L; C kề bên trái K; L nối thẳng sang M; D kề bên trái L; E kề bên trái M; M nằm trong giao lộ; N nối thẳng sang F.

## CI-20c0ac3c-2

Khoảng nên xem trước 5.6–8.6 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,8.2,7.9,0.0,3.3,0,A,H,0.0,0.0
1.0,9.6,8.5,0.3,3.3,0,B,H,0.1,-0.0
2.0,11.4,8.5,2.4,3.3,0,B,I,0.2,0.1
3.0,12.2,8.8,5.5,3.3,0,C,I,0.2,0.1
3.5,12.6,9.6,7.2,3.3,0,C,J,0.2,0.1
4.0,13.2,10.2,8.7,3.4,0,C,K,0.3,0.1
4.5,13.7,10.8,10.1,3.4,0,C,K,0.3,0.1
5.0,13.9,11.4,11.5,3.4,0,D,K,0.4,0.1
5.5,13.9,11.7,12.7,3.4,1,D,K,0.3,0.1
6.0*,14.0,11.8,14.0,3.2,4,D,K,0.3,0.1
6.5*,14.0,11.9,15.1,2.5,7,D,L,0.3,0.0
7.0*,14.1,11.9,16.3,1.7,6,E,L,0.3,0.1
7.5*,14.4,12.2,17.5,1.0,5,E,L,0.2,0.3
8.0*,14.7,12.5,18.5,0.6,3,E,L,0.2,0.8
8.5*,14.7,12.8,19.5,0.3,1,E,M,0.2,1.5
9.0,14.7,12.9,20.5,0.2,1,E,E,0.3,2.2
9.5,14.7,13.0,21.4,0.1,1,F,E,0.3,2.7
10.0,14.7,13.1,22.4,-0.0,1,G,E,0.3,3.0
10.5,15.0,13.1,23.2,-0.1,1,G,E,0.3,3.2
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; C nối thẳng sang D; D nằm trong giao lộ; E nối thẳng sang F; F nối thẳng sang G; H nối thẳng sang I; A kề bên trái H; H nằm trong giao lộ; I nối thẳng sang J; B kề bên trái I; J nối thẳng sang K; K nối thẳng sang L; C kề bên trái K; D kề bên trái L; L nằm trong giao lộ; E kề bên trái M.

## CI-20c0ac3c-3

Khoảng nên xem trước 7.1–10.1 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,6.4,5.5,0.0,-3.2,0,A,I,0.0,0.0
1.0,7.6,6.0,1.5,-3.3,2,A,I,0.0,0.1
2.0,9.1,7.0,3.4,-3.4,2,A,I,-0.1,0.2
3.0,9.7,7.7,5.4,-3.5,2,B,I,-0.1,0.3
4.0,10.2,8.5,7.3,-3.3,2,B,J,0.1,0.4
4.5,10.4,8.8,8.2,-3.3,1,C,J,0.2,0.4
5.0,11.0,9.0,9.2,-3.2,2,D,J,0.3,0.4
5.5,11.5,9.4,10.4,-3.0,4,D,J,0.5,0.5
6.0,12.0,9.6,11.5,-2.6,3,D,K,0.7,0.5
6.5,12.5,9.7,12.9,-2.3,3,D,L,1.1,0.6
7.0,13.2,10.0,14.5,-1.9,2,E,L,1.5,0.5
7.5*,13.7,10.5,16.0,-1.7,1,F,L,1.9,0.4
8.0*,13.4,10.9,17.4,-1.5,2,F,L,2.3,0.4
8.5*,13.3,11.0,18.7,-1.3,2,F,L,2.5,0.5
9.0*,13.4,11.1,19.8,-1.1,1,G,F,2.8,0.6
9.5*,13.3,11.3,20.6,-0.9,0,H,F,3.0,0.7
10.0*,12.9,11.5,21.0,-0.8,0,H,F,3.2,0.8
10.5,12.6,11.7,21.4,-0.8,0,H,F,3.4,0.9
```

Quan hệ làn: A nối thẳng sang B; I kề bên trái A; A nằm trong giao lộ; B nối thẳng sang C; J kề bên trái B; C nối thẳng sang D; K kề bên trái C; D nối thẳng sang E; L kề bên trái D; F kề bên trái E; E nằm trong giao lộ; F nối thẳng sang G; F nằm trong giao lộ; G nối thẳng sang H; I nối thẳng sang J; I nằm trong giao lộ; J nối thẳng sang K; K nối thẳng sang L; L nối thẳng sang F.

## CI-20c0ac3c-4

Khoảng nên xem trước 7.9–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,7.9,5.5,12.5,-3.4,0,A,G,0.0,0.0
1.0,8.5,6.0,14.8,-3.5,0,A,G,-0.0,0.1
2.0,8.5,7.0,16.7,-3.4,0,B,G,0.1,0.2
3.0,8.8,7.7,17.8,-3.4,0,B,G,0.1,0.3
4.0,10.2,8.5,19.2,-3.5,1,C,H,0.1,0.4
5.0,11.4,9.0,21.2,-3.4,0,C,H,0.1,0.4
5.5,11.7,9.4,22.3,-3.4,0,C,H,0.1,0.5
6.0,11.8,9.6,23.4,-3.5,1,C,I,0.1,0.5
6.5,11.9,9.7,24.4,-3.6,1,D,J,0.0,0.6
7.0,11.9,10.0,25.4,-3.8,0,D,J,0.1,0.5
7.5,12.2,10.5,26.3,-3.7,3,D,J,0.3,0.4
8.0*,12.5,10.9,27.2,-3.2,6,D,J,0.8,0.4
8.5*,12.8,11.0,28.1,-2.6,6,E,J,1.5,0.5
9.0*,12.9,11.1,28.8,-2.0,5,F,K,2.2,0.6
9.5*,13.0,11.3,29.5,-1.6,3,F,K,2.7,0.7
10.0*,13.1,11.5,30.0,-1.4,2,F,K,3.0,0.8
10.5*,13.1,11.7,30.8,-1.3,0,F,K,3.2,0.9
```

Quan hệ làn: A nối thẳng sang B; G kề bên trái A; A nằm trong giao lộ; H kề bên trái B; C nối thẳng sang D; J kề bên trái C; K kề bên trái D; D nằm trong giao lộ; F kề bên trái E; G nối thẳng sang H; G nằm trong giao lộ; H nối thẳng sang I; I nối thẳng sang J; J nối thẳng sang K; K nằm trong giao lộ.

## CI-20c0ac3c-5

Khoảng nên xem trước 8.1–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,7.9,6.4,7.9,-0.1,1,A,A,0.0,0.0
1.0,8.5,7.6,8.7,-0.0,1,A,A,-0.0,0.0
2.0,8.5,9.1,8.6,0.0,0,B,A,0.1,-0.1
3.0,8.8,9.7,7.8,-0.1,1,B,B,0.1,-0.1
4.0,10.2,10.2,7.2,-0.3,2,C,B,0.1,0.1
5.0,11.4,11.0,7.3,-0.8,3,C,C,0.1,0.3
5.5,11.7,11.5,7.4,-1.1,3,C,C,0.1,0.5
6.0,11.8,12.0,7.3,-1.5,3,C,C,0.1,0.7
6.5,11.9,12.5,7.0,-1.9,3,D,C,0.0,1.1
7.0,11.9,13.2,6.3,-2.2,2,D,D,0.1,1.5
7.5,12.2,13.7,5.6,-2.3,1,D,G,0.3,1.9
8.0,12.5,13.4,5.1,-2.0,4,D,G,0.8,2.3
8.5*,12.8,13.3,4.7,-1.6,4,E,G,1.5,2.5
9.0*,12.9,13.4,4.4,-1.1,3,F,H,2.2,2.8
9.5*,13.0,13.3,4.3,-0.8,2,F,F,2.7,3.0
10.0*,13.1,12.9,4.4,-0.6,1,F,F,3.0,3.2
10.5*,13.1,12.6,4.7,-0.6,0,F,F,3.2,3.4
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; C nối thẳng sang D; G kề bên trái D; D nằm trong giao lộ; F kề bên trái E; G nối thẳng sang H; G nằm trong giao lộ; H nối thẳng sang F.

## CI-20c3401d-1

Khoảng nên xem trước 3.8–6.8 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.7,9.9,38.9,3.2,0,A,G,0.0,0.0
1.0,2.6,9.5,32.3,3.2,2,A,H,-0.1,0.1
1.5,3.1,9.3,29.1,3.1,2,A,H,-0.2,0.2
2.0,3.4,8.9,26.2,3.1,1,B,H,-0.3,0.2
2.5,3.9,8.1,23.8,3.2,3,B,H,-0.5,0.1
3.0,4.4,7.5,22.1,3.3,1,C,H,-0.7,0.0
3.5,4.7,7.0,21.0,3.2,5,C,H,-0.7,-0.1
4.0*,5.1,6.6,19.9,2.9,8,C,H,-0.9,-0.1
4.5*,5.5,6.6,19.2,2.5,10,D,H,-1.2,-0.1
5.0*,5.9,6.5,18.8,2.0,10,E,H,-1.6,-0.1
5.5*,6.3,6.1,18.6,1.5,8,E,H,-2.1,-0.1
6.0*,6.6,5.8,19.3,1.1,8,E,H,-2.5,-0.1
6.5*,6.9,5.3,20.7,0.7,6,E,H,-2.9,-0.2
7.0,7.0,4.3,22.0,0.4,4,E,I,-3.2,-0.3
7.5,7.1,4.0,22.9,0.2,2,F,I,-3.3,-0.5
8.0,7.0,4.1,24.0,0.1,1,F,J,-3.4,-0.6
8.5,6.6,3.8,25.0,0.1,0,F,J,-3.4,-0.5
9.0,6.2,4.7,25.9,0.1,0,F,E,-3.4,-0.4
9.5,5.6,5.5,26.4,0.1,0,F,E,-3.3,-0.3
10.0,5.2,5.7,26.5,0.1,0,F,E,-3.3,-0.3
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; C nối thẳng sang D; D nằm trong giao lộ; E nối thẳng sang F; D kề bên trái E; E nằm trong giao lộ; G nối thẳng sang H; G nằm trong giao lộ; H nối thẳng sang I; A kề bên trái H; I nối thẳng sang J; B kề bên trái I; J nối thẳng sang E; C kề bên trái J.

## CI-20c3401d-2

Khoảng nên xem trước 4.3–7.3 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.7,5.0,7.9,2.9,1,A,G,0.0,0.0
1.0,2.6,5.2,5.3,2.9,0,A,G,-0.1,-0.5
1.5,3.1,5.3,4.2,2.9,1,A,G,-0.2,-0.6
2.0,3.4,5.0,3.2,3.0,2,B,G,-0.3,-0.6
2.5,3.9,5.1,2.4,3.0,2,B,G,-0.5,-0.6
3.0,4.4,5.2,1.9,3.1,0,C,G,-0.7,-0.8
3.5,4.7,5.3,1.6,3.0,3,C,H,-0.7,-1.0
4.0,5.1,5.4,1.3,2.9,6,C,H,-0.9,-1.2
4.5*,5.5,5.0,1.5,2.5,9,D,I,-1.2,-1.3
5.0*,5.9,4.5,2.2,2.1,9,E,I,-1.6,-1.3
5.5*,6.3,4.1,3.0,1.6,9,E,I,-2.1,-1.3
6.0*,6.6,4.5,3.9,1.1,9,E,E,-2.5,-1.3
6.5*,6.9,5.1,4.7,0.6,7,E,E,-2.9,-1.2
7.0*,7.0,5.8,5.4,0.3,5,E,E,-3.2,-1.2
7.5,7.1,6.1,5.9,0.1,2,F,E,-3.3,-1.1
8.0,7.0,6.0,6.5,-0.0,1,F,E,-3.4,-1.1
8.5,6.6,6.0,6.9,-0.0,0,F,E,-3.4,-1.0
9.0,6.2,6.0,7.0,-0.0,0,F,F,-3.4,-1.0
9.5,5.6,5.9,6.9,-0.0,0,F,F,-3.3,-0.9
10.0,5.2,6.0,6.7,-0.0,0,F,F,-3.3,-0.9
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; C nối thẳng sang D; D nằm trong giao lộ; E nối thẳng sang F; D kề bên trái E; E nằm trong giao lộ; G nối thẳng sang H; A kề bên trái G; H nối thẳng sang I; B kề bên trái H; I nối thẳng sang E; C kề bên trái I.

## CI-20c99dda-1

Khoảng nên xem trước 1.1–4.1 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,15.0,12.1,0.0,3.9,3,A,J,0.0,0.0
0.5,15.5,12.5,0.1,3.8,2,A,J,-0.1,-0.0
1.0,15.7,12.9,1.7,3.4,0,B,J,-0.1,0.1
1.5*,16.0,13.1,3.0,2.9,1,B,K,-0.0,0.4
2.0*,16.1,13.1,4.3,2.3,1,B,K,-0.0,0.9
2.5*,16.3,13.7,5.6,1.7,0,B,K,0.0,1.4
3.0*,15.7,14.2,6.5,1.3,0,C,B,0.1,2.0
3.5*,16.4,15.0,7.5,1.0,1,C,B,0.2,2.5
4.0*,17.3,15.5,8.3,0.6,2,D,C,0.1,2.9
4.5,17.5,16.0,8.9,0.4,2,D,C,0.0,3.3
5.0,17.7,16.6,9.3,0.4,0,E,D,-0.3,3.4
5.5,17.5,16.6,9.8,0.4,1,E,D,-0.3,3.5
6.0,17.5,16.6,10.3,0.3,2,F,E,-0.4,3.4
6.5,17.4,16.5,11.1,0.3,1,F,E,-0.5,3.5
7.0,17.4,15.2,11.9,0.3,0,G,F,-0.6,3.5
8.0,17.4,17.2,12.7,0.4,2,H,G,-0.6,3.3
9.0,17.4,15.8,13.6,0.4,0,I,H,-0.8,3.2
10.0,17.4,17.6,13.6,0.3,0,I,I,-1.0,3.0
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; C nối thẳng sang D; C nằm trong giao lộ; D nối thẳng sang E; E nối thẳng sang F; F nối thẳng sang G; G nối thẳng sang H; H nằm trong giao lộ; I nằm trong giao lộ; J nối thẳng sang K; A kề bên trái J; B kề bên trái K.

## CI-215ddea2-1

Khoảng nên xem trước 9.0–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,13.8,13.2,24.8,3.4,1,A,E,0.0,0.0
1.0,13.8,13.3,25.5,3.5,1,A,E,-0.0,0.0
2.0,13.8,13.5,25.9,3.5,1,A,E,-0.1,-0.0
3.0,13.7,13.5,26.3,3.4,0,A,E,-0.2,-0.2
4.0,13.5,13.6,26.3,3.3,1,A,E,-0.3,-0.3
5.0,12.9,13.7,25.8,3.0,1,A,E,-0.4,-0.3
6.0,12.6,13.4,25.0,2.9,0,B,E,-0.4,-0.2
6.5,12.6,13.2,24.4,3.0,1,B,E,-0.4,-0.1
7.0,12.4,13.6,23.7,3.1,1,B,E,-0.5,0.1
7.5,12.3,13.5,23.1,3.3,2,C,F,-0.4,0.2
8.0,12.3,13.3,22.5,3.3,1,C,F,-0.3,0.2
8.5,12.3,13.4,22.0,3.3,0,C,F,-0.4,0.1
9.0*,12.4,13.7,21.6,3.0,2,C,F,-0.6,0.1
9.5*,12.5,13.5,21.0,2.7,3,D,G,-0.7,-0.1
10.0*,12.6,13.4,20.3,2.2,4,D,G,-0.7,-0.1
10.5*,12.4,13.3,19.8,1.7,5,D,G,-0.7,-0.2
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; C nối thẳng sang D; C nằm trong giao lộ; E nối thẳng sang F; A kề bên trái E; F nối thẳng sang G; B kề bên trái F; C kề bên trái G; G nằm trong giao lộ.

## CI-21627a46-1

Khoảng nên xem trước 1.4–4.4 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,7.8,8.8,9.8,-2.4,0,A,G,0.0,0.0
0.5,7.8,9.0,9.2,-2.3,1,B,G,0.0,-0.1
1.0,7.7,9.0,8.6,-2.2,1,B,G,0.1,-0.2
1.5*,7.6,8.7,8.1,-2.0,2,C,G,0.3,-0.3
2.0*,7.5,8.4,7.7,-1.8,2,C,B,0.4,-0.4
2.5*,7.5,7.8,7.4,-1.7,2,C,B,0.5,-0.4
3.0*,7.5,7.6,7.3,-1.6,3,C,C,0.6,-0.5
3.5*,7.5,7.5,8.1,-1.4,3,C,C,0.5,-0.5
4.0*,7.2,7.0,9.2,-1.3,2,D,C,0.5,-0.5
4.5,7.5,6.7,9.9,-1.2,3,D,C,0.5,-0.6
5.0,7.6,6.6,10.1,-0.9,2,D,C,0.5,-0.7
5.5,7.5,6.5,9.7,-0.6,2,D,C,0.7,-0.8
6.0,7.4,6.6,9.1,-0.4,1,E,D,0.9,-0.9
6.5,7.2,6.8,9.1,-0.4,0,E,D,0.8,-1.0
7.0,7.0,7.0,9.0,-0.4,0,E,D,0.8,-1.2
8.0,6.9,7.5,8.7,-0.2,5,F,E,0.9,-1.5
9.0,7.1,6.9,9.1,-0.7,6,F,E,0.6,-1.5
10.0,6.7,6.3,8.5,-4.0,29,F,F,1.1,-1.7
```

Quan hệ làn: A nối thẳng sang B; G kề bên trái A; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang F; F nằm trong giao lộ.

## CI-21657215-1

Khoảng nên xem trước 6.8–9.8 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,21.5,0.5,13.7,3.7,3,A,H,0.0,0.0
1.0,21.2,15.5,18.7,3.6,3,A,H,-0.1,0.0
2.0,20.7,15.5,24.2,3.7,1,B,I,0.2,0.0
3.0,19.9,15.4,28.8,3.5,3,B,I,0.1,0.0
4.0,18.1,15.4,32.2,3.4,1,C,J,0.0,0.0
4.5,17.1,15.1,33.5,3.3,2,C,J,-0.0,-0.0
5.0,16.6,14.9,34.5,3.2,1,D,J,-0.1,0.0
5.5,15.9,14.5,35.3,3.0,1,D,J,-0.3,0.0
6.0,15.3,14.1,35.9,3.0,2,E,K,-0.4,0.0
6.5,14.4,13.8,36.2,2.9,2,E,K,-0.5,0.0
7.0*,13.6,13.3,36.4,2.7,1,E,K,-0.6,0.0
7.5*,12.7,13.0,36.3,2.4,0,E,K,-0.9,-0.0
8.0*,11.6,12.8,35.9,1.9,1,E,L,-1.4,0.0
8.5*,10.9,12.8,35.2,1.4,2,F,L,-2.0,0.0
9.0*,10.2,12.6,34.1,1.0,1,F,M,-2.4,-0.0
9.5*,9.4,12.2,32.8,0.6,2,F,M,-2.8,0.0
10.0,8.5,11.6,31.3,0.4,2,F,M,-3.0,0.0
10.5,7.7,11.0,29.5,0.3,1,G,M,-3.1,0.0
```

Quan hệ làn: A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; F nối thẳng sang G; H nối thẳng sang I; A kề bên trái I; I nằm trong giao lộ; J nối thẳng sang K; B kề bên trái J; K nối thẳng sang L; C kề bên trái K; L nối thẳng sang M; D kề bên trái L; M nối thẳng sang F; E kề bên trái M.

## CI-21715797-1

Khoảng nên xem trước 0.0–2.6 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0*,10.7,8.7,3.8,2.4,3,A,G,0.0,0.0
0.5*,11.1,8.8,4.7,2.2,3,A,G,-0.1,0.1
1.0*,11.7,9.1,5.9,1.7,3,A,H,-0.2,0.2
1.5*,12.3,9.6,7.3,1.3,4,A,H,-0.3,0.4
2.0*,12.6,9.7,8.7,0.8,4,A,H,-0.3,0.7
2.5*,12.5,10.1,9.8,0.4,3,B,H,-0.3,0.9
3.0,12.3,10.6,10.6,0.2,1,B,A,-0.3,1.3
3.5,12.2,10.9,11.5,0.2,0,B,I,-0.3,1.6
4.0,12.0,11.1,12.2,0.1,0,B,B,-0.2,1.9
4.5,11.9,11.2,13.1,0.1,0,C,B,-0.2,2.1
5.0,11.9,11.3,13.7,0.1,0,C,B,-0.2,2.2
5.5,11.5,11.7,13.7,0.2,1,C,B,-0.2,2.2
6.0,11.5,11.9,13.4,0.3,2,D,C,-0.2,2.2
7.0,11.3,12.4,12.7,0.8,3,E,C,-0.2,2.2
8.0,11.0,13.0,10.4,1.6,5,E,D,-0.2,1.8
9.0,10.8,12.9,7.7,2.4,4,F,E,-0.1,1.0
10.0,10.5,14.0,4.4,2.8,2,F,J,-0.2,-0.1
```

Quan hệ làn: A nối thẳng sang I; A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang F; G nối thẳng sang H; A kề bên trái H; I nằm trong giao lộ; F kề bên trái J.

## CI-21715797-2

Khoảng nên xem trước 9.0–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,10.8,8.7,29.1,0.8,4,A,G,0.0,0.0
1.0,10.9,9.1,30.6,0.3,1,A,H,0.0,0.2
2.0,10.9,9.7,31.9,0.2,1,A,H,0.0,0.7
3.0,10.9,10.6,32.4,0.1,0,B,I,-0.0,1.3
4.0,10.9,11.1,32.6,0.2,1,B,A,-0.0,1.9
5.0,10.9,11.3,33.0,0.5,3,C,A,-0.0,2.2
6.0,10.8,11.9,31.8,1.1,4,D,B,-0.0,2.2
6.5,10.8,12.2,31.0,1.5,5,D,B,-0.0,2.2
7.0,10.8,12.4,30.4,2.0,4,D,B,-0.0,2.2
7.5,10.6,12.7,29.2,2.3,3,E,C,-0.0,2.1
8.0,10.5,13.0,27.6,2.6,2,E,C,-0.0,1.8
8.5,10.6,12.9,26.1,2.8,2,E,D,-0.0,1.4
9.0*,10.7,12.9,24.8,2.6,3,E,D,-0.0,1.0
9.5*,10.8,13.5,23.2,2.3,3,E,J,-0.0,0.4
10.0*,10.9,14.0,21.5,2.0,3,F,K,-0.0,-0.1
10.5*,11.0,14.4,19.5,1.7,3,F,K,-0.0,-0.4
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang F; F nằm trong giao lộ; G nối thẳng sang H; I kề bên trái H; I nối thẳng sang A; J nối thẳng sang K; D kề bên trái J; E kề bên trái K.

## CI-2186b0fe-1

Khoảng nên xem trước 6.1–9.1 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.3,9.0,14.0,33.3,86,A,F,0.0,0.0
1.0,2.5,6.6,7.4,31.8,85,A,G,-0.0,-0.1
2.0,4.5,5.4,1.2,28.2,82,B,G,-0.1,-0.2
3.0,6.2,5.0,0.0,22.8,77,C,H,-0.2,-0.5
3.5,6.6,3.7,-0.0,19.7,74,C,H,-0.2,-0.5
4.0,5.8,1.5,-0.0,16.7,71,C,H,-0.2,-0.6
4.5,5.1,0.2,0.0,14.2,69,C,H,-0.2,-0.6
5.0,5.3,0.4,0.0,11.8,63,C,H,-0.2,-0.6
5.5,5.7,0.2,0.0,9.4,56,C,H,-0.0,-0.6
6.0,6.1,0.0,0.0,7.1,46,C,H,0.2,-0.6
6.5*,6.6,0.6,0.0,5.0,37,D,H,0.6,-0.5
7.0*,7.0,2.2,0.0,3.2,28,D,H,1.1,-0.6
7.5*,7.3,2.6,1.6,1.9,15,E,H,1.0,-0.6
8.0*,7.7,3.6,3.4,1.1,9,E,H,0.9,-0.8
8.5*,8.0,4.6,5.0,0.6,6,E,I,0.8,-0.8
9.0*,8.4,5.7,6.3,0.2,5,E,E,0.7,-0.1
9.5,9.4,6.8,7.5,-0.1,3,E,E,0.6,0.5
10.0,10.1,8.0,8.5,-0.4,3,E,E,0.6,0.8
10.5,10.1,8.8,9.3,-0.6,2,E,E,0.6,1.2
```

Quan hệ làn: A nối thẳng sang B; A nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; C nằm trong giao lộ; D nối thẳng sang I; G nối thẳng sang H; H nối thẳng sang I; H nằm trong giao lộ; I nối thẳng sang E.

## CI-21c15481-1

Khoảng nên xem trước 1.6–4.6 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,12.8,0.3,-0.4,3.2,0,A,I,0.0,0.0
0.5,12.8,8.1,-0.0,3.2,0,A,J,0.0,-0.0
1.0,11.3,6.8,-0.0,3.2,0,B,J,0.1,-0.0
1.5,11.6,6.0,0.0,3.3,0,B,J,0.1,-0.1
2.0*,12.9,5.3,1.5,3.2,2,B,J,0.1,-0.1
2.5*,13.2,5.2,5.5,2.7,7,C,J,0.1,-0.1
3.0*,13.1,5.7,9.3,1.8,8,D,J,0.1,-0.0
3.5*,13.1,6.6,12.7,1.0,6,D,K,0.1,0.1
4.0*,13.2,7.5,15.7,0.5,4,E,K,0.1,0.5
4.5*,13.4,8.1,18.5,0.1,2,E,L,0.1,1.0
5.0,13.5,8.7,21.0,-0.1,1,E,D,0.0,1.5
5.5,13.3,9.2,23.1,-0.3,1,E,D,-0.0,2.1
6.0,13.2,9.6,25.2,-0.3,0,E,D,-0.1,2.5
6.5,13.5,9.9,27.1,-0.3,0,F,E,-0.1,2.8
7.0,13.6,10.2,28.8,-0.4,0,F,E,-0.2,3.1
7.5,13.5,10.5,30.3,-0.4,0,F,E,-0.2,3.2
8.0,13.2,10.8,31.7,-0.5,0,F,E,-0.3,3.3
9.0,13.2,10.9,34.2,-0.5,0,G,F,-0.4,3.3
10.0,13.2,11.0,36.6,-0.4,0,H,F,-0.5,3.3
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; D nối thẳng sang E; D nằm trong giao lộ; E nối thẳng sang F; F nối thẳng sang G; G nối thẳng sang H; G nằm trong giao lộ; I nối thẳng sang J; A kề bên trái I; J nối thẳng sang K; B kề bên trái J; J nằm trong giao lộ; K nối thẳng sang L; C kề bên trái K; D kề bên trái L; L nằm trong giao lộ.

## CI-21eb4db7-1

Khoảng nên xem trước 7.7–10.7 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,9.7,8.1,-9.1,1.6,4,A,H,0.0,0.0
1.0,9.7,8.0,-7.6,2.2,5,B,H,0.7,-0.7
2.0,10.0,7.6,-6.0,3.0,9,B,H,1.2,-0.5
3.0,10.0,7.5,-3.8,3.4,1,B,H,1.4,-0.4
4.0,9.8,8.2,-1.9,3.3,2,B,I,1.6,-0.1
5.0,10.3,7.5,-0.0,3.3,3,C,J,1.7,-0.3
5.5,10.1,7.6,-0.0,3.4,2,D,J,1.7,-0.3
6.0,10.2,7.6,-0.0,3.4,1,D,J,1.7,-0.3
6.5,10.3,7.6,-0.0,3.4,1,D,J,1.7,-0.3
7.0,10.0,7.8,0.0,3.5,0,D,J,1.8,-0.3
7.5,10.2,7.8,0.0,3.4,1,E,K,1.8,-0.2
8.0*,10.6,7.7,0.0,3.2,4,E,L,1.8,-0.2
8.5*,10.7,7.4,0.7,2.6,8,E,L,1.7,-0.1
9.0*,10.6,7.1,2.4,1.9,9,E,L,1.6,0.2
9.5*,10.5,7.1,3.9,1.2,7,F,L,1.7,0.7
10.0*,10.2,7.4,5.3,0.6,8,G,E,1.7,1.2
10.5*,10.2,8.0,6.4,-0.1,8,G,F,1.8,1.7
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; E nối thẳng sang F; F nối thẳng sang G; B kề bên trái H; H nằm trong giao lộ; I nằm trong giao lộ; J nối thẳng sang K; D kề bên trái J; K nối thẳng sang L; E kề bên trái L.

## CI-2208bda4-1

Khoảng nên xem trước 8.8–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,18.2,18.7,71.1,-1.5,2,A,I,0.0,0.0
1.0,18.0,18.8,69.2,-1.9,1,B,J,-0.4,0.2
2.0,17.9,19.1,68.6,-2.4,1,C,K,-1.0,0.3
3.0,17.6,18.6,67.4,-2.7,1,D,L,-1.3,0.4
4.0,17.3,20.2,65.2,-2.8,0,E,A,-1.5,0.5
5.0,17.3,20.1,62.7,-3.0,0,F,B,-1.8,0.4
6.0,17.4,20.0,60.0,-3.0,0,F,M,-2.0,0.4
6.5,17.3,19.9,58.8,-2.9,1,F,N,-2.0,0.4
7.0,17.2,19.9,57.6,-2.9,1,F,O,-2.2,0.6
7.5,17.1,19.7,56.1,-2.9,1,G,O,-2.3,0.7
8.0,16.8,19.9,54.5,-2.8,1,G,P,-2.4,0.8
8.5,16.6,19.9,52.7,-2.6,1,G,P,-2.4,0.7
9.0*,16.4,20.1,50.8,-2.4,1,H,P,-2.4,0.6
9.5*,16.1,19.7,49.0,-2.2,2,H,P,-2.4,0.5
10.0*,15.6,19.4,47.1,-1.9,2,-,P,-2.4,0.3
10.5*,14.8,19.4,44.6,-1.5,2,-,Q,-2.3,0.0
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang M; C nối thẳng sang D; M kề bên trái C; D nối thẳng sang E; N kề bên trái D; D nằm trong giao lộ; E nối thẳng sang F; O kề bên trái E; F nối thẳng sang G; P kề bên trái F; G nối thẳng sang H; Q kề bên trái G; G nằm trong giao lộ; I nối thẳng sang J; J nối thẳng sang K; K nối thẳng sang L; K nằm trong giao lộ; L nối thẳng sang A; M nối thẳng sang N; N nối thẳng sang O; N nằm trong giao lộ; O nối thẳng sang P; P nối thẳng sang Q; Q nằm trong giao lộ.

## CI-2296e06c-1

Khoảng nên xem trước 6.8–9.8 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,0.0,0.2,-0.0,-3.0,2,A,F,0.0,0.0
1.0,0.0,0.0,-0.0,-3.0,2,A,F,0.0,0.0
2.0,0.0,0.0,-0.0,-3.0,2,A,F,0.0,0.0
3.0,0.8,0.0,-0.0,-3.1,2,A,F,-0.0,0.0
4.0,1.8,0.0,-0.0,-3.1,1,A,G,-0.1,0.0
4.5,2.1,0.6,-0.0,-3.1,1,A,G,-0.1,0.0
5.0,2.4,0.3,-0.0,-3.1,0,A,G,-0.1,-0.0
5.5,2.7,0.1,0.0,-3.1,1,B,G,-0.1,-0.0
6.0,2.9,0.1,0.0,-3.0,10,C,G,-0.1,-0.0
6.5,3.0,1.7,0.0,-2.8,13,D,G,-0.1,-0.1
7.0*,3.0,2.6,0.0,-2.4,15,D,G,-0.1,-0.2
7.5*,2.9,2.0,0.0,-2.0,12,D,G,-0.1,-0.3
8.0*,2.9,1.8,0.7,-1.7,6,D,G,-0.1,-0.5
8.5*,3.0,2.4,1.3,-1.6,3,D,G,-0.0,-0.9
9.0*,3.0,3.0,1.5,-1.6,3,D,G,0.2,-1.6
9.5*,3.4,3.4,1.3,-1.9,21,D,B,0.2,-2.5
10.0,4.1,3.7,1.2,-2.8,29,D,C,0.3,-3.7
10.5,4.9,3.8,1.2,-4.0,34,E,H,0.3,-4.0
```

Quan hệ làn: A nối thẳng sang B; A nối thẳng sang D; A nối thẳng sang C; F kề bên trái A; B nằm trong giao lộ; G kề bên trái C; C nằm trong giao lộ; D nối thẳng sang E; D nằm trong giao lộ; F nối thẳng sang G; G nằm trong giao lộ; H nối thẳng sang E; H nằm trong giao lộ.

## CI-22a0b253-1

Khoảng nên xem trước 7.9–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,7.4,11.3,57.6,-2.8,3,A,F,0.0,0.0
1.0,7.2,11.3,53.7,-2.6,1,A,F,0.1,-0.1
2.0,7.6,11.4,49.8,-2.9,1,B,G,-0.4,-0.1
3.0,8.1,11.5,46.2,-2.7,0,C,H,-0.1,0.0
4.0,7.8,11.7,42.5,-2.7,0,D,H,-0.1,0.0
5.0,7.0,11.4,38.3,-2.7,0,D,H,-0.1,-0.0
5.5,7.0,11.5,36.0,-2.8,1,D,I,-0.2,-0.1
6.0,7.0,11.4,33.6,-3.0,2,E,I,-0.3,-0.2
6.5,7.1,11.7,31.4,-3.2,1,E,J,-0.5,-0.2
7.0,7.6,11.4,29.6,-3.2,0,E,J,-0.4,-0.3
7.5,8.5,11.6,28.1,-2.9,0,E,K,-0.1,-0.3
8.0*,9.5,11.6,26.9,-2.5,0,E,K,0.3,-0.2
8.5*,9.8,11.4,25.9,-2.2,1,-,L,0.7,-0.2
9.0*,9.6,11.1,25.0,-1.9,1,-,L,1.1,-0.2
9.5*,9.5,11.3,24.2,-1.6,1,-,M,1.4,-0.1
10.0*,9.4,11.0,23.4,-1.4,2,-,M,1.7,0.0
10.5*,9.3,11.1,22.5,-1.2,2,-,M,1.9,0.0
```

Quan hệ làn: A nối thẳng sang B; I kề bên trái A; B nối thẳng sang C; J kề bên trái B; D nối thẳng sang E; L kề bên trái D; M kề bên trái E; F nối thẳng sang G; G nối thẳng sang H; H nối thẳng sang I; H nằm trong giao lộ; I nối thẳng sang J; K nối thẳng sang L; L nối thẳng sang M.

## CI-22ac1aac-1

Khoảng nên xem trước 8.7–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: bus.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,4.4,9.1,24.1,4.2,0,A,G,0.0,0.0
1.0,6.7,10.4,18.2,4.4,0,A,G,0.1,-0.8
2.0,5.9,9.1,18.7,4.5,1,B,G,0.2,-0.2
3.0,5.6,9.5,18.6,4.6,0,B,H,0.3,0.2
4.0,5.0,10.0,14.4,4.8,4,C,I,0.5,0.1
5.0,7.8,10.2,11.6,5.0,2,C,J,0.7,0.0
6.0,8.4,12.2,8.4,4.9,2,C,K,0.8,-0.1
6.5,9.0,11.2,7.7,4.8,2,C,K,0.9,-0.1
7.0,9.3,10.6,8.1,4.7,0,C,K,1.0,-0.1
7.5,9.6,10.9,8.2,4.8,1,C,K,1.0,-0.0
8.0,9.6,11.0,7.5,4.9,0,D,K,1.0,0.2
8.5,9.5,10.9,7.5,4.9,1,E,K,1.0,0.4
9.0*,9.4,10.8,8.3,4.8,1,E,K,1.0,0.4
9.5*,9.7,10.8,8.5,4.3,1,E,K,0.5,0.3
10.0*,10.4,10.8,8.9,2.5,10,E,L,-1.3,0.2
10.5*,11.2,10.8,7.4,0.7,19,F,F,-3.1,0.3
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; C nối thẳng sang D; C nằm trong giao lộ; D nối thẳng sang E; E nằm trong giao lộ; E kề bên trái F; F nằm trong giao lộ; G nối thẳng sang H; H nối thẳng sang I; I nối thẳng sang J; A kề bên trái I; J nối thẳng sang K; B kề bên trái J; K nối thẳng sang L; C kề bên trái K; K nằm trong giao lộ; L nối thẳng sang F; D kề bên trái L.
