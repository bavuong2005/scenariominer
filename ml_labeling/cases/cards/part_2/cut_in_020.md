# Cut-in, phần 2, lô 20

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

## CI-59c22e18-1

Khoảng nên xem trước 2.5–5.5 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,13.9,12.5,23.7,3.6,0,A,I,0.0,0.0
0.5,14.4,12.6,24.3,3.6,0,B,I,0.1,0.1
1.0,14.0,12.7,24.9,3.7,0,B,I,0.2,0.2
1.5,13.8,12.8,25.4,3.8,0,C,J,0.4,0.2
2.0,13.5,13.3,25.7,3.7,2,D,K,0.5,0.2
2.5*,13.4,13.7,25.8,3.4,3,E,K,0.5,0.3
3.0*,13.2,13.3,25.8,2.8,3,E,L,0.5,0.3
3.5*,13.1,13.1,25.7,2.3,3,E,M,0.4,0.3
4.0*,13.0,12.9,25.6,1.7,3,F,N,0.2,0.5
4.5*,13.6,13.1,25.8,1.2,3,F,N,0.2,0.7
5.0*,14.3,13.3,26.2,0.8,3,G,O,0.1,1.2
5.5*,14.2,13.4,26.7,0.6,2,G,O,0.1,1.6
6.0,14.0,13.2,27.1,0.4,2,G,E,0.0,2.1
6.5,13.5,13.0,27.4,0.2,2,H,F,0.0,2.5
7.0,13.1,12.9,27.6,0.1,1,H,G,-0.0,2.9
7.5,12.8,12.7,27.7,-0.1,1,-,G,-0.2,3.1
8.0,12.2,12.4,27.3,-0.0,0,-,G,-0.4,3.3
8.5,10.4,12.3,26.3,-0.1,0,-,G,-0.5,3.4
9.0,9.4,12.2,25.0,-0.2,0,-,H,-0.7,3.6
10.0,9.9,11.8,22.2,-0.4,0,-,-,-1.0,3.7
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang F; F nối thẳng sang G; G nối thẳng sang H; G nằm trong giao lộ; I nằm trong giao lộ; J nằm trong giao lộ; K nối thẳng sang L; A kề bên trái K; L nối thẳng sang M; B kề bên trái L; M nối thẳng sang N; C kề bên trái M; N nối thẳng sang O; D kề bên trái N; E kề bên trái O.

## CI-59c22e18-2

Khoảng nên xem trước 8.0–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,14.4,11.0,0.0,-3.3,0,A,L,0.0,0.0
1.0,14.2,11.0,0.0,-3.2,1,B,M,0.0,0.0
2.0,13.4,11.0,1.6,-3.0,3,C,N,0.2,0.0
3.0,13.6,11.0,4.6,-3.0,3,D,O,0.2,-0.0
4.0,13.8,11.0,7.5,-3.1,2,E,O,0.2,-0.0
5.0,13.7,11.0,10.3,-3.1,3,F,P,0.2,-0.0
5.5,13.8,10.9,11.8,-3.1,3,F,Q,0.3,-0.0
6.0,14.0,10.9,13.4,-3.1,2,F,R,0.4,-0.0
6.5,14.2,11.0,15.0,-2.9,2,G,R,0.5,0.0
7.0,14.0,11.0,16.7,-2.7,3,G,R,0.7,0.0
7.5,14.1,11.0,18.2,-2.5,4,H,R,0.9,0.0
8.0*,14.1,11.1,19.7,-2.3,3,I,R,1.1,-0.0
8.5*,13.9,11.1,21.1,-2.1,3,J,S,1.2,0.0
9.0*,13.8,11.1,22.5,-1.9,3,J,S,1.4,-0.0
9.5*,13.8,11.1,23.9,-1.7,3,K,T,1.7,-0.0
10.0*,13.6,11.1,25.1,-1.5,3,K,T,1.9,-0.0
10.5*,13.3,11.2,26.2,-1.3,4,K,U,2.1,-0.0
```

Quan hệ làn: A nối thẳng sang B; L kề bên trái A; B nối thẳng sang C; M kề bên trái B; C nối thẳng sang D; N kề bên trái C; O kề bên trái D; E nối thẳng sang F; P kề bên trái E; R kề bên trái F; F nằm trong giao lộ; G nối thẳng sang H; S kề bên trái G; H nối thẳng sang I; T kề bên trái H; I nối thẳng sang J; U kề bên trái I; L nối thẳng sang M; M nối thẳng sang N; N nối thẳng sang O; P nối thẳng sang R; P nối thẳng sang Q; Q nằm trong giao lộ; R nằm trong giao lộ; S nối thẳng sang T; T nối thẳng sang U.

## CI-59d4a8a2-1

Khoảng nên xem trước 0.0–2.3 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0*,11.3,11.3,16.2,2.3,3,A,D,0.0,0.0
0.5*,11.3,11.0,16.2,1.9,5,A,D,-0.0,-0.0
1.0*,11.1,10.7,16.3,1.3,5,A,D,-0.0,0.0
1.5*,11.4,10.5,16.7,0.8,4,A,D,0.0,0.3
2.0*,11.5,10.3,17.0,0.4,4,A,E,0.0,0.6
2.5,10.2,10.7,16.7,0.1,3,A,E,-0.0,1.2
3.0,9.3,10.8,16.4,-0.2,3,A,A,-0.1,1.7
3.5,9.4,10.6,15.9,-0.5,3,A,A,-0.2,2.1
4.0,8.5,10.7,14.7,-0.6,3,A,A,-0.3,2.5
4.5,8.0,10.9,13.5,-0.6,2,A,A,-0.3,2.9
5.0,8.1,10.0,12.6,-0.6,2,A,A,-0.4,3.1
6.0,9.0,10.4,11.0,-0.6,2,B,A,-0.4,3.2
7.0,9.5,7.9,11.6,-0.5,0,B,A,-0.3,3.2
8.0,9.5,8.2,12.4,-0.8,7,B,B,-0.5,3.2
9.0,9.6,8.1,14.4,-1.0,2,C,B,-0.1,3.2
10.0,9.7,8.3,15.8,-1.1,0,C,B,0.0,3.3
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; A kề bên trái E.

## CI-59d4a8a2-2

Khoảng nên xem trước 8.9–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,9.3,0.5,-8.5,-3.1,5,A,G,0.0,0.0
1.0,11.9,4.3,-1.7,-2.9,4,A,G,0.1,0.0
2.0,11.9,5.9,0.0,-2.9,2,B,G,0.2,0.1
3.0,12.4,7.1,2.4,-2.9,1,B,G,0.3,0.1
4.0,13.6,8.8,7.3,-2.8,1,C,G,0.3,0.1
5.0,13.6,9.6,11.8,-2.8,1,C,H,0.4,0.1
6.0,13.3,10.2,15.1,-2.7,1,D,H,0.4,0.1
6.5,12.7,10.5,16.3,-2.6,0,D,H,0.5,0.2
7.0,12.3,10.4,17.3,-2.6,1,E,H,0.5,0.2
7.5,11.5,10.1,18.0,-2.5,0,E,I,0.6,0.2
8.0,10.8,9.8,18.5,-2.4,2,F,I,0.6,0.2
8.5,9.7,9.6,18.6,-2.2,1,F,I,0.7,0.1
9.0*,8.7,9.4,18.3,-2.2,2,F,J,0.7,0.1
9.5*,7.6,9.1,17.6,-2.1,1,F,J,0.7,0.1
10.0*,6.4,8.5,16.6,-1.9,1,F,J,0.8,0.1
10.5*,4.8,7.7,15.4,-1.6,1,F,K,1.1,0.0
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; G kề bên trái B; B nằm trong giao lộ; C nối thẳng sang D; H kề bên trái C; D nối thẳng sang E; I kề bên trái D; E nối thẳng sang F; J kề bên trái E; K kề bên trái F; G nối thẳng sang H; G nằm trong giao lộ; H nối thẳng sang I; I nối thẳng sang J; J nối thẳng sang K.

## CI-59dea45d-1

Khoảng nên xem trước 4.3–7.3 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,8.8,10.2,21.7,3.2,1,A,H,0.0,0.0
1.0,9.4,10.1,21.7,3.1,1,A,H,0.0,-0.2
1.5,9.7,10.0,20.7,3.1,1,B,I,0.0,-0.2
2.0,10.1,9.8,20.7,3.2,0,B,I,0.1,-0.1
2.5,10.3,9.8,21.3,3.2,1,B,I,0.1,-0.1
3.0,10.5,9.7,22.2,3.0,1,B,I,0.1,-0.2
3.5,10.9,9.5,22.8,2.9,2,C,I,0.1,-0.1
4.0,11.2,9.5,23.0,2.6,2,C,I,0.1,-0.1
4.5*,11.4,9.5,23.6,2.4,3,C,J,0.1,-0.1
5.0*,11.7,9.5,24.8,2.1,3,C,J,0.1,-0.1
5.5*,11.9,9.8,25.8,1.8,3,D,J,0.1,0.1
6.0*,12.1,10.1,26.3,1.6,1,E,K,0.1,0.2
6.5*,12.3,10.7,27.0,1.5,0,E,K,0.1,0.4
7.0*,12.3,11.2,27.6,1.5,0,E,K,0.1,0.7
7.5,12.4,11.8,28.1,1.6,2,F,K,0.1,0.9
8.0,12.5,12.1,28.4,1.8,3,G,L,0.1,1.2
8.5,12.6,12.3,28.2,2.2,3,G,L,0.1,1.4
9.0,12.6,12.6,28.2,2.5,3,G,E,0.1,1.6
9.5,12.7,13.0,28.2,2.8,3,G,E,0.1,1.6
10.0,12.7,13.4,28.0,3.1,3,G,F,0.1,1.5
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang F; F nối thẳng sang G; H nối thẳng sang I; I nối thẳng sang J; A kề bên trái I; I nằm trong giao lộ; J nối thẳng sang K; B kề bên trái J; K nối thẳng sang L; C kề bên trái K; D kề bên trái L.

## CI-59ee75f9-1

Khoảng nên xem trước 8.7–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,8.8,9.0,12.1,3.3,0,A,F,0.0,0.0
1.0,8.6,10.4,11.3,3.5,1,A,G,0.2,-0.5
2.0,8.7,10.3,9.3,3.5,0,A,G,0.2,-0.4
3.0,8.1,8.9,8.0,3.3,1,A,G,0.1,-0.4
4.0,7.3,8.6,8.2,3.0,2,B,G,0.1,-0.4
5.0,7.1,8.9,6.4,3.0,0,B,G,0.0,-0.2
6.0,6.8,8.1,4.1,3.0,2,B,H,0.0,-0.0
6.5,6.3,6.0,3.9,3.1,5,B,H,0.1,-0.1
7.0,6.4,5.7,4.5,3.1,5,C,H,0.1,-0.1
7.5,7.1,5.7,5.1,3.1,4,D,H,0.0,-0.1
8.0,6.4,5.7,5.4,3.0,4,D,H,-0.0,-0.1
8.5,6.0,5.5,5.9,2.9,2,D,I,-0.0,-0.2
9.0*,6.2,6.1,6.0,2.5,4,D,I,-0.0,-0.1
9.5*,6.5,5.8,6.6,2.1,7,D,I,-0.1,-0.1
10.0*,6.3,3.9,7.7,1.8,8,E,I,-0.0,-0.1
10.5*,6.0,2.7,9.2,1.6,7,E,I,0.1,-0.0
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang D; B nối thẳng sang C; C nằm trong giao lộ; D nối thẳng sang E; D nằm trong giao lộ; F nối thẳng sang G; G nối thẳng sang H; A kề bên trái G; H nối thẳng sang I; B kề bên trái H; D kề bên trái I; I nằm trong giao lộ.

## CI-59f4851e-1

Khoảng nên xem trước 1.4–4.4 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,17.8,11.9,12.2,3.3,2,A,J,0.0,0.0
0.5,17.7,11.9,14.5,3.2,2,B,J,-0.1,-0.0
1.0,17.6,11.9,18.0,3.0,3,C,J,-0.0,-0.0
1.5*,18.9,11.9,21.4,2.8,3,C,J,-0.2,-0.0
2.0*,19.3,12.2,24.8,2.4,4,D,J,-0.6,-0.0
2.5*,18.9,12.2,28.0,2.1,5,D,J,-1.0,0.1
3.0*,18.8,12.2,31.3,1.6,5,E,K,-1.3,0.1
3.5*,19.0,12.2,34.7,0.9,6,F,K,-1.7,0.1
4.0*,19.0,12.3,38.1,-0.0,7,F,E,-2.0,0.1
4.5,19.4,12.3,41.6,-1.0,6,F,E,-2.3,0.1
5.0,19.5,12.3,45.2,-1.9,4,F,E,-2.5,0.0
5.5,19.5,12.2,48.8,-2.5,3,F,E,-2.7,0.1
6.0,19.5,12.2,52.5,-3.0,2,G,F,-2.8,0.3
6.5,19.7,12.4,56.2,-3.2,1,G,F,-3.0,0.5
7.0,19.6,12.6,59.7,-3.4,1,G,F,-3.1,0.8
8.0,19.7,13.1,66.4,-3.7,1,H,F,-3.2,1.8
9.0,19.6,14.7,71.9,-4.1,1,H,L,-3.2,2.7
10.0,19.5,16.4,76.0,-4.2,1,I,M,-3.1,3.3
```

Quan hệ làn: A nối thẳng sang C; A nằm trong giao lộ; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; D nối thẳng sang L; E nối thẳng sang F; D kề bên trái E; F nối thẳng sang G; L kề bên trái F; F nằm trong giao lộ; G nối thẳng sang H; M kề bên trái G; H nối thẳng sang I; J nối thẳng sang K; J nằm trong giao lộ; K nối thẳng sang E; C kề bên trái K; L nối thẳng sang M; L nằm trong giao lộ.

## CI-59f4851e-2

Khoảng nên xem trước 2.0–5.0 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,17.8,6.1,0.0,3.3,2,A,J,0.0,0.0
0.5,17.7,12.1,1.0,3.2,2,B,J,-0.1,0.0
1.0,17.6,12.0,4.4,3.1,2,C,J,-0.0,0.0
1.5,18.9,12.0,8.0,3.0,3,C,K,-0.2,0.0
2.0*,19.3,11.9,11.4,2.6,5,D,L,-0.6,-0.0
2.5*,18.9,11.8,14.9,2.1,5,D,L,-1.0,0.0
3.0*,18.8,11.7,18.4,1.6,4,E,E,-1.3,0.0
3.5*,19.0,11.6,22.2,1.2,4,F,E,-1.7,0.0
4.0*,19.0,11.6,26.0,0.8,3,F,E,-2.0,0.1
4.5*,19.4,11.6,29.9,0.5,2,F,E,-2.3,0.2
5.0*,19.5,11.7,33.8,0.2,2,F,F,-2.5,0.3
5.5,19.5,11.7,37.7,0.0,1,F,F,-2.7,0.3
6.0,19.5,11.7,41.7,-0.1,1,G,F,-2.8,0.4
6.5,19.7,11.7,45.7,-0.1,0,G,F,-3.0,0.4
7.0,19.6,11.8,49.6,-0.1,0,G,F,-3.1,0.4
7.5,19.6,11.9,53.6,-0.1,0,H,F,-3.1,0.5
8.0,19.7,12.0,57.5,-0.1,0,H,F,-3.2,0.5
9.0,19.6,11.9,65.3,0.0,0,H,F,-3.2,0.6
10.0,19.5,11.9,73.1,0.3,1,I,G,-3.1,0.5
```

Quan hệ làn: A nối thẳng sang C; A nằm trong giao lộ; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; E nối thẳng sang F; D kề bên trái E; F nối thẳng sang G; F nằm trong giao lộ; G nối thẳng sang H; H nối thẳng sang I; J nối thẳng sang L; J nằm trong giao lộ; K nối thẳng sang L; K nằm trong giao lộ; L nối thẳng sang E; C kề bên trái L.

## CI-59f4851e-3

Khoảng nên xem trước 5.5–8.5 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,17.2,11.9,-14.9,3.2,0,A,G,0.0,0.0
1.0,17.1,11.9,-10.2,3.2,1,A,G,-0.1,-0.0
2.0,17.0,12.2,-5.3,3.3,0,A,G,-0.1,-0.0
2.5,16.9,12.2,-2.9,3.2,0,A,G,-0.2,0.1
3.0,16.8,12.2,-0.5,3.1,1,B,H,-0.2,0.1
3.5,16.7,12.2,-0.0,3.1,0,B,H,-0.2,0.1
4.0,17.0,12.3,-0.0,3.1,0,C,I,-0.2,0.1
4.5,17.1,12.3,0.0,3.0,0,C,I,-0.3,0.1
5.0,17.0,12.3,0.0,3.0,1,C,I,-0.3,0.0
5.5*,16.8,12.2,1.8,2.9,1,D,I,-0.3,0.1
6.0*,16.6,12.2,3.7,2.7,2,D,J,-0.2,0.3
6.5*,15.4,12.4,5.5,2.3,4,D,J,-0.1,0.5
7.0*,16.6,12.6,7.7,1.7,5,D,J,-0.0,0.8
7.5*,18.0,12.8,10.1,1.0,6,D,J,-0.1,1.3
8.0*,18.3,13.1,12.4,0.4,6,D,J,-0.2,1.8
8.5*,18.3,13.8,14.4,-0.0,5,E,D,-0.3,2.3
9.0,18.3,14.7,16.2,-0.3,4,E,D,-0.4,2.7
9.5,18.3,15.7,17.7,-0.6,5,E,D,-0.6,3.0
10.0,18.5,16.4,19.2,-1.0,5,F,E,-0.9,3.3
10.5,18.6,16.1,20.4,-1.5,6,F,E,-1.2,3.4
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; D nằm trong giao lộ; E nối thẳng sang F; G nối thẳng sang H; G nằm trong giao lộ; H nối thẳng sang I; B kề bên trái H; I nối thẳng sang J; C kề bên trái I; D kề bên trái J; J nằm trong giao lộ.

## CI-59f4851e-4

Khoảng nên xem trước 6.6–9.6 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,17.8,17.2,31.7,0.0,2,A,A,0.0,0.0
1.0,17.6,17.1,32.7,-0.1,2,B,A,-0.0,-0.1
2.0,19.3,17.0,34.7,-0.6,4,C,A,-0.6,-0.1
3.0,18.8,16.8,36.4,-1.3,4,D,B,-1.3,-0.2
4.0,19.0,17.0,38.6,-2.2,3,E,C,-2.0,-0.2
4.5,19.4,17.1,39.8,-2.5,1,E,C,-2.3,-0.3
5.0,19.5,17.0,41.1,-2.6,1,E,C,-2.5,-0.3
5.5,19.5,16.8,42.5,-2.6,1,E,I,-2.7,-0.3
6.0,19.5,16.6,44.4,-2.8,0,F,I,-2.8,-0.2
6.5,19.7,15.4,46.3,-2.7,1,F,I,-3.0,-0.1
7.0*,19.6,16.6,47.6,-2.5,1,F,I,-3.1,-0.0
7.5*,19.6,18.0,48.6,-2.2,2,G,I,-3.1,-0.1
8.0*,19.7,18.3,49.7,-1.7,4,G,I,-3.2,-0.2
8.5*,19.8,18.3,50.5,-1.0,4,G,J,-3.2,-0.3
9.0*,19.6,18.3,51.2,-0.3,4,G,J,-3.2,-0.4
9.5*,19.4,18.3,51.9,0.6,4,H,J,-3.2,-0.6
10.0,19.5,18.5,52.3,1.4,5,H,K,-3.1,-0.9
10.5,19.5,18.6,52.8,2.3,5,H,K,-3.0,-1.2
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang I; D nối thẳng sang E; C kề bên trái D; E nối thẳng sang F; I kề bên trái E; E nằm trong giao lộ; F nối thẳng sang G; J kề bên trái F; G nối thẳng sang H; K kề bên trái G; I nối thẳng sang J; I nằm trong giao lộ; J nối thẳng sang K.

## CI-5a2bb262-1

Khoảng nên xem trước 4.5–7.5 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,9.0,7.8,-7.1,4.1,1,A,G,0.0,0.0
1.0,10.0,8.7,-6.0,3.9,1,A,H,0.0,0.2
1.5,10.4,8.6,-4.9,3.8,1,B,I,0.1,0.1
2.0,10.8,8.4,-3.7,3.8,0,B,I,-0.0,-0.0
2.5,11.4,7.9,-2.1,3.9,1,C,I,-0.1,-0.1
3.0,12.0,7.4,-0.0,4.0,1,C,I,-0.0,-0.2
3.5,12.3,7.1,-0.0,4.2,1,C,I,0.1,-0.2
4.0,12.6,6.1,0.0,4.3,1,D,J,0.2,-0.2
4.5*,12.7,5.7,0.5,4.0,6,D,J,0.2,-0.1
5.0*,12.8,5.7,4.0,3.2,9,D,J,0.2,0.0
5.5*,12.6,5.9,7.2,2.2,8,D,J,0.3,0.3
6.0*,12.5,6.6,10.0,1.7,4,E,J,0.4,0.8
6.5*,12.5,7.3,12.7,1.3,3,E,J,0.4,1.3
7.0*,12.2,7.6,15.0,1.0,1,E,J,0.3,1.9
7.5*,11.8,8.1,16.9,0.9,0,E,D,0.2,2.4
8.0,11.4,8.5,18.5,0.9,0,E,E,0.1,2.8
8.5,10.9,8.8,19.6,0.9,0,F,E,0.3,3.0
9.0,10.3,9.3,20.1,1.0,0,F,E,0.5,3.2
9.5,10.0,9.7,20.2,1.0,0,F,E,0.6,3.2
10.0,9.3,9.5,20.1,1.0,0,F,E,0.8,3.2
10.5,8.5,9.3,20.0,1.1,0,F,E,1.3,3.3
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; C nối thẳng sang D; D nối thẳng sang E; E nối thẳng sang F; F nằm trong giao lộ; G nối thẳng sang H; A kề bên trái G; G nằm trong giao lộ; H nối thẳng sang I; B kề bên trái H; I nối thẳng sang J; C kề bên trái I; D kề bên trái J.

## CI-5a5824ab-1

Khoảng nên xem trước 8.1–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,7.4,15.3,43.1,3.0,1,A,F,0.0,0.0
1.0,14.8,15.7,41.0,3.2,0,A,F,0.1,-0.0
2.0,15.1,15.7,39.4,3.3,1,B,F,0.1,-0.1
3.0,15.3,14.8,39.8,3.5,0,C,G,0.0,-0.3
4.0,15.4,14.7,39.9,3.3,1,C,H,-0.1,-0.5
5.0,15.4,15.0,41.0,2.9,2,C,H,-0.2,-0.5
5.5,15.4,15.1,40.0,2.7,1,C,H,-0.1,-0.7
6.0,15.4,15.5,39.7,2.7,0,D,I,-0.3,-0.7
6.5,15.5,15.4,39.7,2.6,1,D,I,-0.3,-0.7
7.0,15.5,15.0,39.9,2.6,1,D,I,-0.3,-0.6
7.5,15.4,14.6,40.3,2.7,1,D,I,-0.3,-0.5
8.0,15.4,14.5,40.7,2.7,0,D,I,-0.3,-0.3
8.5*,15.1,14.7,40.8,2.6,2,D,I,-0.3,-0.2
9.0*,14.9,15.1,40.9,2.3,3,D,J,-0.4,-0.2
9.5*,14.5,15.2,40.7,1.8,5,D,J,-0.3,-0.1
10.0*,14.1,14.7,40.5,1.1,6,E,J,-0.3,-0.1
10.5*,13.7,13.9,40.3,0.2,7,E,J,-0.4,-0.2
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; D nối thẳng sang E; G nối thẳng sang H; A kề bên trái G; H nối thẳng sang I; B kề bên trái H; H nằm trong giao lộ; I nối thẳng sang J; C kề bên trái I; D kề bên trái J.

## CI-5a5824ab-2

Khoảng nên xem trước 8.6–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,11.6,15.3,35.3,3.3,7,A,G,0.0,0.0
1.0,12.5,15.7,31.7,3.4,3,A,G,-0.1,-0.0
2.0,15.7,15.7,30.1,3.4,0,B,G,-0.1,-0.1
3.0,16.4,14.8,31.2,3.5,2,C,H,-0.3,-0.3
4.0,16.7,14.7,32.7,3.6,1,D,I,-0.3,-0.5
5.0,16.4,15.0,34.6,3.6,1,D,I,-0.2,-0.5
6.0,14.8,15.5,33.0,3.4,0,D,J,0.0,-0.7
6.5,15.1,15.4,32.9,3.4,0,E,J,-0.1,-0.7
7.0,15.5,15.0,33.1,3.3,0,E,J,-0.1,-0.6
7.5,15.7,14.6,33.5,3.2,0,E,J,-0.3,-0.5
8.0,16.0,14.5,33.9,3.2,1,E,J,-0.3,-0.3
8.5,15.9,14.7,34.2,3.1,0,E,J,-0.5,-0.2
9.0*,15.7,15.1,34.6,2.8,2,E,K,-0.7,-0.2
9.5*,14.9,15.2,34.5,2.3,4,E,K,-0.8,-0.1
10.0*,13.7,14.7,34.1,1.8,5,E,K,-0.8,-0.1
10.5*,13.1,13.9,33.8,1.1,6,F,K,-0.8,-0.2
```

Quan hệ làn: A nối thẳng sang B; A nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; C nằm trong giao lộ; D nối thẳng sang E; E nối thẳng sang F; H nối thẳng sang I; A kề bên trái H; I nối thẳng sang J; C kề bên trái I; I nằm trong giao lộ; J nối thẳng sang K; D kề bên trái J; E kề bên trái K.

## CI-5a5824ab-3

Khoảng nên xem trước 8.8–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,7.4,14.6,9.6,3.4,0,A,F,0.0,0.0
1.0,14.8,14.6,10.0,3.5,0,A,G,0.1,-0.0
2.0,15.1,14.7,10.2,3.6,0,B,G,0.1,-0.1
3.0,15.3,14.8,10.5,3.8,1,C,H,0.0,-0.1
4.0,15.4,14.9,11.1,4.1,1,C,I,-0.1,-0.3
5.0,15.4,15.0,11.4,4.0,1,C,I,-0.2,-0.6
6.0,15.4,15.2,11.5,3.8,1,D,I,-0.3,-0.7
6.5,15.5,15.1,11.6,3.7,1,D,I,-0.3,-0.7
7.0,15.5,15.0,11.7,3.6,1,D,J,-0.3,-0.6
7.5,15.4,14.9,11.9,3.5,1,D,J,-0.3,-0.5
8.0,15.4,14.8,11.5,3.4,0,D,J,-0.3,-0.3
8.5,15.1,14.7,11.6,3.4,0,D,J,-0.3,-0.3
9.0*,14.9,14.5,12.3,3.4,0,D,J,-0.4,-0.2
9.5*,14.5,14.3,12.0,3.4,0,D,J,-0.3,-0.2
10.0*,14.1,13.8,12.2,2.5,10,E,J,-0.3,-0.2
10.5*,13.7,12.8,12.2,1.2,11,E,J,-0.4,-0.3
```

Quan hệ làn: A nối thẳng sang B; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; D nối thẳng sang E; F nối thẳng sang G; G nối thẳng sang H; A kề bên trái G; H nối thẳng sang I; B kề bên trái H; H nằm trong giao lộ; I nối thẳng sang J; C kề bên trái I; D kề bên trái J.

## CI-5a66059a-1

Khoảng nên xem trước 1.0–4.0 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,7.9,7.0,0.4,-2.8,4,A,G,0.0,0.0
0.5,8.2,7.1,0.7,-2.6,4,A,G,0.1,-0.1
1.0*,8.3,7.4,1.1,-2.4,2,A,H,0.2,-0.4
1.5*,8.3,7.5,1.6,-2.3,2,A,H,0.2,-0.5
2.0*,8.4,7.4,2.1,-2.0,4,B,H,0.2,-0.5
2.5*,8.8,7.6,2.6,-1.6,6,B,I,0.2,-0.7
3.0*,9.7,7.4,3.5,-1.2,5,B,I,0.1,-1.0
3.5*,10.4,7.7,4.5,-0.8,3,C,B,-0.0,-1.4
4.0*,10.8,8.9,5.4,-0.5,1,C,B,-0.3,-1.9
4.5,11.1,9.2,6.5,-0.5,0,C,B,-0.7,-2.3
5.0,11.5,9.2,7.6,-0.5,1,C,C,-1.1,-2.8
5.5,11.7,9.6,8.7,-0.6,0,D,C,-1.6,-3.2
6.0,11.9,9.9,9.6,-0.5,1,D,C,-2.0,-3.5
6.5,11.7,10.1,10.5,-0.3,2,D,C,-2.3,-3.9
7.0,11.3,10.0,11.3,-0.2,1,D,C,-2.5,-4.3
8.0,10.0,9.2,12.5,-0.1,1,E,D,-2.5,-5.0
9.0,8.2,8.7,12.7,-0.2,1,E,D,-2.5,-5.4
10.0,5.9,7.1,12.0,-0.3,1,F,E,-2.5,-5.5
```

Quan hệ làn: A nối thẳng sang B; H kề bên trái A; A nằm trong giao lộ; B nối thẳng sang C; I kề bên trái B; D nối thẳng sang E; C kề bên trái D; E nối thẳng sang F; G nối thẳng sang I; G nằm trong giao lộ; H nối thẳng sang I; H nằm trong giao lộ.

## CI-5a66059a-2

Khoảng nên xem trước 5.4–8.4 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,7.0,6.5,17.4,5.0,6,A,-,0.0,0.0
1.0,7.4,7.4,17.7,5.6,8,B,A,-0.4,-3.1
2.0,7.4,8.2,17.8,5.6,1,B,H,-0.5,-5.7
2.5,7.6,8.8,17.2,5.1,0,C,-,-0.7,-6.7
3.0,7.4,8.9,16.3,4.9,2,C,-,-1.0,-8.2
3.5,7.7,8.6,15.8,4.5,0,D,-,-1.4,-10.9
4.0,8.9,8.5,15.0,4.1,2,D,-,-1.9,-14.6
4.5,9.2,8.2,14.5,3.7,2,D,I,-2.3,-17.8
5.0,9.2,8.1,15.0,3.3,3,E,J,-2.8,-18.5
5.5*,9.6,7.9,15.9,2.9,4,E,J,-3.2,-18.7
6.0*,9.9,7.8,16.6,2.6,2,E,J,-3.5,-18.7
6.5*,10.1,7.6,18.1,2.2,7,E,J,-3.9,-18.8
7.0*,10.0,7.6,19.0,1.6,5,E,F,-4.3,-18.8
7.5*,9.6,7.5,20.3,1.0,7,F,F,-4.6,-18.9
8.0*,9.2,7.2,21.5,0.3,7,F,F,-5.0,-18.9
8.5,9.0,6.9,22.2,-0.2,6,F,F,-5.3,-18.9
9.0,8.7,6.7,23.8,-0.7,5,F,F,-5.4,-19.0
9.5,7.9,6.5,25.6,-0.9,3,G,F,-5.5,-19.0
10.0,7.1,6.0,25.5,-1.1,3,G,F,-5.5,-18.8
10.5,6.0,5.4,24.9,-1.2,2,G,F,-5.5,-18.7
```

Quan hệ làn: A nối thẳng sang C; A nằm trong giao lộ; B nối thẳng sang C; B nằm trong giao lộ; D nối thẳng sang E; C kề bên trái D; F nối thẳng sang G; E kề bên trái F; H nối thẳng sang D; A kề bên trái H; H nằm trong giao lộ; I nối thẳng sang J; I nằm trong giao lộ; J nối thẳng sang F; D kề bên trái J.

## CI-5a66059a-3

Khoảng nên xem trước 6.1–9.1 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,7.1,7.9,21.0,-4.4,1,A,E,0.0,0.0
1.0,8.3,7.5,20.0,-4.3,1,B,E,-0.5,0.3
2.0,8.2,8.1,19.9,-4.0,3,B,E,-0.4,1.2
3.0,6.8,8.6,18.3,-3.6,2,B,E,-0.1,0.9
3.5,6.6,9.1,16.9,-3.5,1,C,E,-0.0,0.5
4.0,6.5,9.1,15.7,-3.5,1,C,E,-0.0,0.3
4.5,6.4,9.0,14.6,-3.5,0,C,E,-0.0,0.3
5.0,6.3,8.5,13.8,-3.5,1,C,E,0.0,0.2
5.5,6.8,7.7,13.3,-3.3,2,C,F,0.1,0.2
6.0,7.1,7.2,12.9,-3.2,1,C,G,0.1,0.3
6.5*,7.7,7.2,12.8,-3.0,2,D,G,0.3,0.3
7.0*,8.0,7.7,12.8,-2.3,4,D,G,0.9,0.3
7.5*,8.2,8.4,12.9,-1.7,5,D,G,1.3,0.2
8.0*,9.3,9.3,12.6,-1.6,4,D,G,1.2,0.1
8.5*,8.6,10.2,11.8,-1.6,5,D,H,0.9,-0.0
9.0*,7.6,10.8,10.7,-1.4,6,D,H,0.7,-0.2
9.5,8.1,10.9,9.9,-1.2,2,D,H,0.6,-0.4
10.0,8.6,10.6,9.5,-0.9,3,D,H,0.7,-0.7
10.5,8.3,10.1,9.3,-0.7,3,D,H,0.6,-1.1
```

Quan hệ làn: A nối thẳng sang C; F kề bên trái A; A nằm trong giao lộ; B nối thẳng sang C; E kề bên trái B; B nằm trong giao lộ; C nối thẳng sang D; G kề bên trái C; H kề bên trái D; E nối thẳng sang G; E nằm trong giao lộ; F nối thẳng sang G; F nằm trong giao lộ; G nối thẳng sang H.

## CI-5a66059a-4

Khoảng nên xem trước 8.3–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,7.1,7.1,-0.0,4.3,6,A,F,0.0,0.0
1.0,7.3,8.3,-0.0,4.0,3,A,G,-0.5,-0.5
2.0,7.3,8.2,-0.0,3.8,1,B,G,-0.8,-0.4
3.0,6.6,6.8,-0.0,3.7,3,A,G,-0.7,-0.1
4.0,6.6,6.5,-0.0,3.7,1,C,H,-0.4,-0.0
5.0,8.3,6.3,-0.0,3.5,1,C,H,-0.6,0.0
5.5,9.0,6.8,-0.0,3.4,2,C,H,-0.7,0.1
6.0,10.1,7.1,0.0,3.2,4,C,H,-0.8,0.1
6.5,11.1,7.7,0.0,2.5,9,D,I,-0.9,0.3
7.0,12.2,8.0,0.6,1.9,2,D,I,-1.0,0.9
7.5,12.1,8.2,2.0,2.0,4,D,I,-1.2,1.3
8.0,11.9,9.3,3.8,2.2,0,D,I,-1.3,1.2
8.5*,11.0,8.6,5.2,2.0,2,D,I,-1.5,0.9
9.0*,10.1,7.6,6.1,1.8,1,D,I,-1.7,0.7
9.5*,9.5,8.1,6.5,1.4,3,D,I,-2.1,0.6
10.0*,9.1,8.6,6.7,1.0,4,E,I,-2.5,0.7
10.5*,8.4,8.3,6.9,0.7,4,E,I,-2.8,0.6
```

Quan hệ làn: A nối thẳng sang C; A nằm trong giao lộ; B nối thẳng sang C; B nằm trong giao lộ; C nối thẳng sang D; F nối thẳng sang H; B kề bên trái F; F nằm trong giao lộ; G nối thẳng sang H; A kề bên trái G; G nằm trong giao lộ; H nối thẳng sang I; C kề bên trái H; I nối thẳng sang E; D kề bên trái I.

## CI-5aa241f8-1

Khoảng nên xem trước 0.6–3.6 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,3.4,0.0,3.3,9.7,81,A,D,0.0,0.0
0.5,6.3,0.0,3.9,7.5,71,A,E,0.3,0.0
1.0*,5.9,0.0,5.1,4.7,55,A,E,0.3,0.0
1.5*,5.7,0.1,6.4,2.6,39,A,E,0.3,-0.0
2.0*,5.6,2.5,7.8,1.1,26,A,D,0.4,-0.1
2.5*,5.9,3.2,9.4,0.0,15,A,E,0.3,-0.3
3.0*,6.5,3.2,10.9,-0.6,7,B,D,-0.1,-0.7
3.5*,7.1,3.8,12.3,-0.9,3,B,D,-0.3,-1.7
4.0,7.8,4.9,13.6,-1.0,0,B,E,-0.4,-2.0
4.5,8.5,6.0,14.9,-0.9,1,B,A,-0.4,-1.6
5.0,8.9,6.4,16.3,-0.8,1,B,E,-0.4,-0.2
5.5,9.4,6.8,17.6,-0.7,1,B,B,-0.3,-0.1
6.0,9.7,7.3,18.8,-0.6,2,B,B,-0.3,-0.1
6.5,10.0,7.7,20.0,-0.4,1,B,B,-0.3,-0.0
7.0,10.4,8.1,21.1,-0.3,1,B,B,-0.3,-0.0
8.0,10.8,8.9,23.0,-0.3,0,C,B,-0.2,-0.2
9.0,10.8,9.4,24.6,-0.3,0,C,B,-0.3,-0.4
10.0,10.6,9.9,25.5,-0.3,0,C,C,-0.2,-0.6
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; B nối thẳng sang C; D nằm trong giao lộ; E nối thẳng sang B; E nằm trong giao lộ.

## CI-5aa9c65d-1

Khoảng nên xem trước 8.6–10.9 s (dòng có dấu *). xe chen: vehicle; xe bị chen: vehicle.

```
t,v_chen,v_bichen,truoc,lech,goc,lan_chen,lan_bichen,ngang_chen,ngang_bichen
0.0,12.5,9.3,76.5,-12.2,1,A,C,0.0,0.0
1.0,11.3,10.5,76.0,-13.2,3,A,D,0.8,1.8
2.0,7.9,11.5,75.6,-11.7,7,A,E,1.6,1.6
3.0,7.2,12.4,76.2,-7.1,6,B,F,0.8,1.1
4.0,6.8,12.9,76.0,-3.1,3,B,G,0.0,1.2
5.0,6.7,13.0,67.6,-2.9,0,B,H,-0.2,-0.3
6.0,7.1,12.8,63.1,-2.8,3,B,H,-0.1,0.0
6.5,6.6,12.0,60.5,-2.7,4,B,H,-0.1,0.0
7.0,7.3,12.4,58.0,-2.7,5,B,H,0.0,0.1
7.5,6.7,12.3,55.0,-2.7,4,B,H,-0.0,0.2
8.0,5.4,12.1,51.7,-2.8,3,B,I,-0.2,0.5
8.5,4.5,11.9,48.1,-2.9,3,B,A,-0.3,0.8
9.0*,3.7,11.4,44.4,-2.7,3,B,J,-0.2,1.8
9.5*,3.3,10.2,40.2,-2.2,6,B,B,0.2,2.5
10.0*,3.2,11.6,35.4,-1.0,9,B,B,1.4,2.4
10.5*,4.0,11.9,29.7,0.9,21,B,B,3.3,2.3
```

Quan hệ làn: A nối thẳng sang B; A nằm trong giao lộ; C nối thẳng sang E; C nằm trong giao lộ; D nối thẳng sang E; D nằm trong giao lộ; E nối thẳng sang F; F nối thẳng sang G; G nối thẳng sang H; H nối thẳng sang I; H nối thẳng sang A; I nằm trong giao lộ; J nối thẳng sang B; J nằm trong giao lộ.
