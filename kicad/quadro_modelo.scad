// ---------------------------------------------------------------- modelo do quadro (kicad/quadro_modelo.scad)
// parte = "base" | "meio" | "topo" | "espacadores" (cada uma no z = 0, para imprimir) | "montagem" | "explodida"
parte = "montagem";

bc = borracha * (1 - compressao);          // borracha comprimida
z_b  = piso + pecas_baixo + folga_pecas;   // face de baixo do andar de baixo (peças viradas para baixo)
z_bt = z_b + esp;
z_c  = z_bt + entre;                       // face de baixo do andar de cima
z_ct = z_c + esp;
z_meio0 = z_bt + bc;  z_meio1 = z_c - bc;
z_topo0 = z_ct + bc;  z_topo1 = caixa_alt - almofada * (1 - compressao);
assert(z_topo1 - z_topo0 >= 2, "a caixa é baixa demais para o anel de cima");
assert(z_ct + pecas_cima < caixa_alt - 0.5, "peças do andar de cima encostam na tampa");

function uniao(a, b) = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])];
function cresce(r, d) = [r[0] - d, r[1] - d, r[2] + d, r[3] + d];
U = uniao(placa_baixo, placa_cima);
fora = cresce(U, folga + parede);          // contorno de fora do quadro
dentro = cresce(U, folga);

module ret(r) { translate([r[0], r[1]]) square([r[2] - r[0], r[3] - r[1]]); }
module laje(r, z0, z1) { translate([0, 0, z0]) linear_extrude(z1 - z0) ret(r); }

// lado dos conectores do andar de baixo: o mais perto do centro médio de todos eles (antes usava só o primeiro da
// lista, e o J3 no canto esquerdo punha os recortes dos plugues do lado errado)
function soma(v) = len(v) ? v * [for (i = v) 1] : 0;
cx_ = len(conectores) ? soma([for (c = conectores) (c[0] + c[2]) / 2]) / len(conectores) : 0;
cy_ = len(conectores) ? soma([for (c = conectores) (c[1] + c[3]) / 2]) / len(conectores) : 0;
dist = [cx_ - placa_baixo[0], placa_baixo[2] - cx_, cy_ - placa_baixo[1], placa_baixo[3] - cy_];
lado = search(min(dist), dist)[0];         // 0 esq, 1 dir, 2 baixo (y-), 3 cima (y+)

// caminho do plugue: da frente do conector para fora do quadro, embaixo do andar de baixo
module plugue(c) {
    m = 1.5; L = 60;
    r = lado == 0 ? [c[0] - L, c[1] - m, c[2], c[3] + m] : lado == 1 ? [c[0], c[1] - m, c[2] + L, c[3] + m]
      : lado == 2 ? [c[0] - m, c[1] - L, c[2] + m, c[3]] : [c[0] - m, c[1], c[2] + m, c[3] + L];
    laje(r, piso, z_b + 0.01);
}

cantos = [[fora[0] - 1, fora[1] - 1], [fora[2] + 1, fora[1] - 1], [fora[0] - 1, fora[3] + 1], [fora[2] + 1, fora[3] + 1]];
module bossas(z0, z1, furo) {
    for (p = cantos) translate([p[0], p[1], z0]) difference() {
        cylinder(d = 8, h = z1 - z0);
        if (furo) translate([0, 0, -1]) cylinder(d = 3.4, h = z1 - z0 + 2);
    }
}
module furos_bossas(z0, z1, d) { for (p = cantos) translate([p[0], p[1], z0]) cylinder(d = d, h = z1 - z0); }

// posição do quadro na caixa: encostado (pelas abas) na parede oposta aos conectores, centrado no outro eixo;
// o lado dos conectores fica com o espaço dos plugues
gx = (lado == 0) ? caixa_int[0] - 1 - fora[2] : (lado == 1) ? 1 - fora[0] : (caixa_int[0] - fora[2] - fora[0]) / 2;
gy = (lado == 2) ? caixa_int[1] - 1 - fora[3] : (lado == 3) ? 1 - fora[1] : (caixa_int[1] - fora[3] - fora[1]) / 2;
// (gx, gy): deslocamento das coordenadas da placa para as da caixa (canto de dentro em 0, 0)
ressaltos = [[ressalto_recuo, ressalto_recuo], [caixa_int[0] - ressalto_recuo, ressalto_recuo],
             [ressalto_recuo, caixa_int[1] - ressalto_recuo], [caixa_int[0] - ressalto_recuo, caixa_int[1] - ressalto_recuo]];
module tira_ressaltos() {
    for (p = ressaltos) translate([p[0] - gx, p[1] - gy, -1]) cylinder(d = ressalto_d + 1, h = caixa_alt + 2);
}
// abas no piso até as paredes da caixa (0,3 mm de folga), duas por lado, fora do caminho dos plugues
module abas() {
    a = 6;
    meio_x = (fora[0] + fora[2]) / 2; meio_y = (fora[1] + fora[3]) / 2;
    lx = (fora[2] - fora[0]) * 0.3; ly = (fora[3] - fora[1]) * 0.3;
    x_esq = -gx + 0.3; x_dir = caixa_int[0] - gx - 0.3; y_baixo = -gy + 0.3; y_cima = caixa_int[1] - gy - 0.3;
    for (s = [-1, 1]) {
        // esquerda e direita
        if (lado != 0) translate([x_esq, meio_y + s * ly - a / 2, 0]) cube([fora[0] - x_esq + 0.1, a, piso + 4]);
        if (lado != 1) translate([fora[2] - 0.1, meio_y + s * ly - a / 2, 0]) cube([x_dir - fora[2] + 0.1, a, piso + 4]);
        if (lado != 2) translate([meio_x + s * lx - a / 2, y_baixo, 0]) cube([a, fora[1] - y_baixo + 0.1, piso + 4]);
        if (lado != 3) translate([meio_x + s * lx - a / 2, fora[3] - 0.1, 0]) cube([a, y_cima - fora[3] + 0.1, piso + 4]);
    }
    // no lado dos conectores: trilhos nas pontas (os plugues passam entre eles)
    if (lado == 2) for (x = [fora[0], fora[2] - a]) translate([x, y_baixo, 0]) cube([a, fora[1] - y_baixo + 0.1, piso + 2]);
    if (lado == 3) for (x = [fora[0], fora[2] - a]) translate([x, fora[3] - 0.1, 0]) cube([a, y_cima - fora[3] + 0.1, piso + 2]);
    if (lado == 0) for (y = [fora[1], fora[3] - a]) translate([x_esq, y, 0]) cube([fora[0] - x_esq + 0.1, a, piso + 2]);
    if (lado == 1) for (y = [fora[1], fora[3] - a]) translate([fora[2] - 0.1, y, 0]) cube([x_dir - fora[2] + 0.1, a, piso + 2]);
}

// ---- berço dos soquetes: retângulo do corpo crescido df na frente (lado dos plugues), dt atrás e dl nos lados
function ext(r, df, dt, dl) =
    lado == 2 ? [r[0] - dl, r[1] - df, r[2] + dl, r[3] + dt] : lado == 3 ? [r[0] - dl, r[1] - dt, r[2] + dl, r[3] + df]
  : lado == 0 ? [r[0] - df, r[1] - dl, r[2] + dt, r[3] + dl] : [r[0] - dt, r[1] - dl, r[2] + df, r[3] + dl];
// faixa atrás do corpo (de a até b além da face de trás), na largura do corpo crescida dl
function tras(r, a, b, dl) =
    lado == 2 ? [r[0] - dl, r[3] + a, r[2] + dl, r[3] + b] : lado == 3 ? [r[0] - dl, r[1] - b, r[2] + dl, r[1] - a]
  : lado == 0 ? [r[2] + a, r[1] - dl, r[2] + b, r[3] + dl] : [r[0] - b, r[1] - dl, r[0] - a, r[3] + dl];
// faixa na frente da face (de 0 até p para fora), do lado k (0 ou 1) do corpo, de "dentro" (entra na face) a "fora"
function orelha_r(r, p, dentro, fora, k) =
    lado == 2 ? (k == 0 ? [r[0] - fora, r[1] - p, r[0] + dentro, r[1]] : [r[2] - dentro, r[1] - p, r[2] + fora, r[1]])
  : lado == 3 ? (k == 0 ? [r[0] - fora, r[3], r[0] + dentro, r[3] + p] : [r[2] - dentro, r[3], r[2] + fora, r[3] + p])
  : lado == 0 ? (k == 0 ? [r[0] - p, r[1] - fora, r[0], r[1] + dentro] : [r[0] - p, r[3] - dentro, r[0], r[3] + fora])
  :             (k == 0 ? [r[2], r[1] - fora, r[2] + p, r[1] + dentro] : [r[2], r[3] - dentro, r[2] + p, r[3] + fora]);
function topo_berco(cp) = z_b - cp[4] - berco_folga;        // altura do bloco sob o corpo
module berco(cp) {
    zt = topo_berco(cp); lt = berco_lado + labio[0]; lb = berco_lado + bochecha[0];
    // bloco sob o corpo, sem a frente: embaixo da frente do soquete fica a rampa da trava, onde o braço do plugue engata
    prof = lado >= 2 ? cp[3] - cp[1] : cp[2] - cp[0];
    laje(ext(cp, -min(trava_livre, prof - 3), lt, lb), 0, max(zt, piso));
    laje(tras(cp, berco_lado - 0.01, lt, lb), zt - 0.02, zt + labio[1]);                              // lábio atrás do canto de baixo
    for (k = [-1, 1]) {                                     // bochechas nos lados, do piso para cima (imprimível)
        b_ = lado >= 2 ? (k < 0 ? [cp[0] - lb, 0, cp[0] - berco_lado, 0] : [cp[2] + berco_lado, 0, cp[2] + lb, 0])
                       : (k < 0 ? [0, cp[1] - lb, 0, cp[1] - berco_lado] : [0, cp[3] + berco_lado, 0, cp[3] + lb]);
        e_ = ext(cp, orelha[0], lt, lb);
        laje(lado >= 2 ? [b_[0], e_[1], b_[2], e_[3]] : [e_[0], b_[1], e_[2], b_[3]], 0, zt + bochecha[1]);
    }
    for (k = [0, 1]) laje(orelha_r(cp, orelha[0], orelha[1], lb, k), 0, zt + bochecha[1]);   // orelhas na frente
}
module cavidade(cp) { laje(ext(cp, -0.01, berco_lado, berco_lado), topo_berco(cp), z_b + 0.01); }
// barra das abraçadeiras: ponte entre os trilhos do lado dos conectores, com vão por baixo para a abraçadeira passar
module barra_chicote() {
    if (len(corpos)) {
        f = lado == 2 ? min([for (c = corpos) c[1]]) : lado == 3 ? max([for (c = corpos) c[3]])
          : lado == 0 ? min([for (c = corpos) c[0]]) : max([for (c = corpos) c[2]]);
        d0 = barra[0]; d1 = barra[0] + barra[1];
        r = lado == 2 ? [fora[0], f - d1, fora[2], f - d0] : lado == 3 ? [fora[0], f + d0, fora[2], f + d1]
          : lado == 0 ? [f - d1, fora[1], f - d0, fora[3]] : [f + d0, fora[1], f + d1, fora[3]];
        // só se couber antes da parede da caixa
        dentro_caixa = lado == 2 ? r[1] > -gy + 0.5 : lado == 3 ? r[3] < caixa_int[1] - gy - 0.5
                     : lado == 0 ? r[0] > -gx + 0.5 : r[2] < caixa_int[0] - gx - 0.5;
        if (dentro_caixa) {
            laje(r, barra[2], barra[2] + 2.4);                                           // a barra, no ar
            // pés nas pontas, até o fundo da caixa (sobre os trilhos)
            for (k = [0, 1]) laje(lado >= 2 ? [k ? fora[2] - 6 : fora[0], r[1], k ? fora[2] : fora[0] + 6, r[3]]
                                           : [r[0], k ? fora[3] - 6 : fora[1], r[2], k ? fora[3] : fora[1] + 6], 0, barra[2] + 2.4);
        } else echo("AVISO: a barra das abraçadeiras não cabe antes da parede da caixa");
    }
}

module coluna(p, z1) {
    translate([p[0], p[1], 0]) difference() {
        cylinder(d = 7, h = z1);
        translate([0, 0, z1 - 6]) cylinder(d = 4.0, h = 7);       // inserto M3 de latão (prensado a quente)
        translate([0, 0, -1]) cylinder(d = 2.6, h = z1);           // ponta do parafuso
    }
}

module base() {
    difference() {
    union() {
    difference() {
        union() {
            laje(fora, 0, piso);
            difference() { laje(fora, 0, z_meio0); laje(dentro, -1, z_meio0 + 1); }       // paredes
            // ressalto sob as bordas do andar de baixo (borracha em cima)
            difference() { laje(cresce(placa_baixo, folga), 0, z_b - bc); laje(cresce(placa_baixo, -faixa), -1, z_b); }
            for (f = concat(furos_comuns, furos_so_baixo)) coluna(f, z_b);
            for (f = furos_so_cima) coluna(f, z_c);
            for (p = postes) translate([p[0], p[1], 0]) difference() {
                cylinder(d = 6, h = z_b - 0.75);                                     // ponta de silicone de 1 mm
                translate([0, 0, z_b - 0.75 - 0.5]) cylinder(d = 4.4, h = 1);
            }
            bossas(0, z_meio0, false);
            abas();
        }
        for (c = conectores) plugue(c);
        for (r = interligacao) laje(cresce(r, 1), piso, z_b + 0.01);                // pinos da barra que passam
        furos_bossas(z_meio0 - 8, z_meio0 + 1, 4.0);                                  // insertos dos 4 parafusos
        // drenos no piso (longe de colunas e postes)
        for (fx = [0.25, 0.75], fy = [0.25, 0.75]) translate([U[0] + fx * (U[2] - U[0]), U[1] + fy * (U[3] - U[1]), -1]) cylinder(d = 3, h = piso + 2);
        tira_ressaltos();
    }
    for (cp = corpos) berco(cp);
    barra_chicote();
    }
    for (cp = corpos) cavidade(cp);
    tira_ressaltos();
    }
}

module meio() {
    difference() {
        union() {
            difference() {
                laje(fora, z_meio0, z_meio1);
                laje(cresce(placa_baixo, -faixa), z_meio0 - 1, z_meio1 + 1);
                laje(cresce(placa_cima, -faixa), z_meio0 - 1, z_meio1 + 1);
            }
            bossas(z_meio0, z_topo0, true);
            // no lado sem o andar de baixo, o anel desce até o andar de baixo (parede) e segura o andar de cima
        }
        for (r = interligacao) laje(cresce(r, 1), z_meio0 - 1, z_meio1 + 1);
        // o andar de cima passa pelo meio das bossas: rebaixo do andar de cima nas bordas
        difference() { laje(cresce(placa_cima, folga), z_meio1, z_topo0 + 1); laje(cresce(placa_cima, -faixa), z_meio1 - 1, z_topo0 + 2); }
        tira_ressaltos();
    }
}

module topo() {
    difference() {
        union() {
            difference() { laje(fora, z_topo0, z_topo1); laje(cresce(placa_cima, -faixa), z_topo0 - 1, z_topo1 + 1); }
            bossas(z_topo0, z_topo1, true);
        }
        furos_bossas(z_topo1 - 3, z_topo1 + 1, 6.2);                                  // cabeça do M3
        // rebaixos das almofadas de borracha (8 x 8 mm) nos meios dos lados
        for (p = [[(fora[0] + fora[2]) / 2, fora[1] + 3], [(fora[0] + fora[2]) / 2, fora[3] - 3],
                  [fora[0] + 3, (fora[1] + fora[3]) / 2], [fora[2] - 3, (fora[1] + fora[3]) / 2]])
            translate([p[0] - 4, p[1] - 4, z_topo1 - 0.5]) cube([8, 8, 1]);
        tira_ressaltos();
    }
}

module espacadores() {
    for (i = [0:len(furos_comuns) - 1]) translate([i * 10, 0, 0]) difference() {
        cylinder(d = 6.5, h = entre); translate([0, 0, -1]) cylinder(d = 3.4, h = entre + 2);
    }
}

module placas() {
    color([0.1, 0.5, 0.2, 0.7]) laje(placa_baixo, z_b, z_bt);
    color([0.1, 0.5, 0.2, 0.7]) laje(placa_cima, z_c, z_ct);
    color([0.2, 0.2, 0.2]) for (c = conectores) laje(c, z_b - pecas_baixo, z_b);
}
module caixa() {
    color([0.7, 0.7, 0.75, 0.25]) translate([-gx, -gy, 0]) difference() {
        translate([-3, -3, -3]) cube([caixa_int[0] + 6, caixa_int[1] + 6, caixa_alt + 3]);
        cube([caixa_int[0], caixa_int[1], caixa_alt + 1]);
    }
}

if (parte == "base") base();
if (parte == "meio") translate([0, 0, -z_meio0]) meio();
if (parte == "topo") translate([0, 0, z_topo1]) mirror([0, 0, 1]) topo();     // de cabeça para baixo
if (parte == "espacadores") espacadores();
if (parte == "montagem") { color("orange") base(); color("gold") meio(); color("khaki") topo(); placas(); caixa(); }
if (parte == "explodida") {
    color("orange") base(); translate([0, 0, 10]) placas();
    translate([0, 0, 25]) color("gold") meio(); translate([0, 0, 45]) color("khaki") topo();
}
