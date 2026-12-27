/* SPDX-License-Identifier: GPL-2.0-only
 * GFX Cinema Firmware display and standby behaviour, applied while a 4:3
 * movie table is loaded. The stored recording aspect remains 16:9. */
    {0x01157e24u, 0xe5d33070u, 0xe3a03000u}, /* UI aspect 4:3 */
    {0x01157e94u, 0xe5d33070u, 0xe3a03000u}, /* UI aspect 4:3 */
    {0x01157fe0u, 0xe5d33070u, 0xe3a03000u}, /* UI aspect 4:3 */
    {0x0115812cu, 0xe5d33070u, 0xe3a03000u}, /* UI aspect 4:3 */
    {0x01158278u, 0xe5d33070u, 0xe3a03000u}, /* UI aspect 4:3 */
    {0x01182924u, 0x15d33070u, 0x13a03000u}, /* UI aspect 4:3 */
    {0x01182d88u, 0x15d33070u, 0x13a03000u}, /* UI aspect 4:3 */
    {0x020d4838u, 0x15d33070u, 0x13a03000u}, /* UI aspect 4:3 */
    {0x020d4c7cu, 0x15d33070u, 0x13a03000u}, /* UI aspect 4:3 */
    {0x020d4fd0u, 0x15d33070u, 0x13a03000u}, /* UI aspect 4:3 */
    {0x020e6bacu, 0x15d33070u, 0x13a03000u}, /* UI aspect 4:3 */
    {0x020ec8c4u, 0xe5d30070u, 0xe3a00000u}, /* UI aspect 4:3 */
    {0x02101000u, 0xe5d53070u, 0xe3a03000u}, /* UI aspect 4:3 */
    {0x021085dcu, 0xe5d13070u, 0xe3a03000u}, /* UI aspect 4:3 */
    {0x0218cc2cu, 0x15d33070u, 0x13a03000u}, /* UI aspect 4:3 */
    {0x02261f68u, 0xe5d3a070u, 0xe3a0a000u}, /* UI aspect 4:3 */
    {0x02263010u, 0xe5d44070u, 0xe3a04000u}, /* UI aspect 4:3 */
    {0x0226f1acu, 0xe5d20070u, 0xe3a00000u}, /* UI aspect 4:3 */
    {0x0226f2bcu, 0xe5d20070u, 0xe3a00000u}, /* UI aspect 4:3 */
    {0x0226f3b4u, 0xe5d46070u, 0xe3a06000u}, /* UI aspect 4:3 */
    {0x0226f70cu, 0xe5d40070u, 0xe3a00000u}, /* UI aspect 4:3 */
    {0x0228d490u, 0xe5d40070u, 0xe3a00000u}, /* UI aspect 4:3 */
    {0x0228d4a8u, 0xe5d42070u, 0xe3a02000u}, /* UI aspect 4:3 */
    {0x0236df24u, 0xe3a00013u, 0xe3a00019u}, /* standby readout 19 -> 25 */
    {0x0236df3cu, 0x03a00014u, 0x03a00019u}, /* standby readout 20 -> 25 */
    {0x0236df40u, 0x13a00011u, 0x13a00019u}, /* standby readout 17 -> 25 */
    /* Recording rows 23/24 are shared by both 4:3 sizes in pro_cinema_pair.inc. */
    {0x0236dfb4u, 0xe3a00012u, 0xe3a00019u}, /* standby readout 18 -> 25 */
    {0x025170f4u, 0x83a03000u, 0x83a03001u}, /* EVF DMA offset zero */
    {0x0251a078u, 0x1afffff2u, 0xeafffff2u}, /* DIS/EIS off */
    {0x02553dd0u, 0x02553e18u, 0x02553e48u}, /* standby phase AF 7 */
    {0x02553dd4u, 0x02553e20u, 0x02553e48u}, /* standby phase AF 8 */
    {0x02553dd8u, 0x02553e28u, 0x02553e48u}, /* standby phase AF 9 */
    {0x0274c0e8u, 0x00001207u, 0x0000120au}, /* optical black, request 111 */
    {0x0274c0f4u, 0x00001308u, 0x0000130au}, /* optical black, request 112 */
    {0x0274c100u, 0x00001409u, 0x0000140au}, /* optical black, request 113 */
    {0x0274c10cu, 0x00001409u, 0x0000140au}, /* optical black, request 114 */
    {0x0274c118u, 0x00001409u, 0x0000140au}, /* optical black, request 115 */
    {0x0274c124u, 0x00001409u, 0x0000140au}, /* optical black, request 116 */
    {0x0274c130u, 0x00001409u, 0x0000140au}, /* optical black, request 117 */
    {0x0274c13cu, 0x00001409u, 0x0000140au}, /* optical black, request 118 */
    {0x0274c148u, 0x00001409u, 0x0000140au}, /* optical black, request 119 */
    {0x0274c154u, 0x00001409u, 0x0000140au}, /* optical black, request 120 */
    {0x0274c160u, 0x00001409u, 0x0000140au}, /* optical black, request 121 */
    {0x0275b2d0u, 0x00000000u, 0x00000010u}, /* standby SLVS-EC 7 */
    {0x0275b2d4u, 0x00000000u, 0x00000010u}, /* standby SLVS-EC 7 */
    {0x0275b2d8u, 0x00000000u, 0x00000f50u}, /* standby SLVS-EC 7 */
    {0x0275b2e0u, 0x00000000u, 0x00000020u}, /* standby SLVS-EC 7 */
    {0x0275b2e4u, 0x00000000u, 0x000005b0u}, /* standby SLVS-EC 7 */
    {0x0275b2e8u, 0x00000000u, 0x00001000u}, /* standby SLVS-EC 7 */
    {0x0275b2f0u, 0x00000000u, 0x00000010u}, /* standby SLVS-EC 8 */
    {0x0275b2f4u, 0x00000000u, 0x00000010u}, /* standby SLVS-EC 8 */
    {0x0275b2f8u, 0x00000000u, 0x00000f50u}, /* standby SLVS-EC 8 */
    {0x0275b300u, 0x00000000u, 0x00000020u}, /* standby SLVS-EC 8 */
    {0x0275b304u, 0x00000000u, 0x000005b0u}, /* standby SLVS-EC 8 */
    {0x0275b308u, 0x00000000u, 0x00001000u}, /* standby SLVS-EC 8 */
    {0x0275b314u, 0x0000016cu, 0x00000010u}, /* standby SLVS-EC 9 */
    {0x0275b318u, 0x00002df0u, 0x00000f50u}, /* standby SLVS-EC 9 */
    {0x0275b320u, 0x0000017cu, 0x00000020u}, /* standby SLVS-EC 9 */
    {0x0275b324u, 0x00000454u, 0x000005b0u}, /* standby SLVS-EC 9 */
    {0x0275b7a0u, 0x2e00000eu, 0x0f80000eu}, /* standby geometry 7 -> 10 */
    {0x0275b7a4u, 0x001004eeu, 0x001005d0u}, /* standby geometry 7 -> 10 */
    {0x0275b7a8u, 0x0f30009au, 0x0f300010u}, /* standby geometry 7 -> 10 */
    {0x0275b7acu, 0x00000454u, 0x000005c0u}, /* standby geometry 7 -> 10 */
    {0x0275b7b0u, 0x0f50009au, 0x0f500010u}, /* standby geometry 7 -> 10 */
    {0x0275b7b4u, 0x00100454u, 0x001005c0u}, /* standby geometry 7 -> 10 */
    {0x0275b7b8u, 0x0f2f00aau, 0x0f2f0020u}, /* standby geometry 7 -> 10 */
    {0x0275b7bcu, 0x00130444u, 0x001305b0u}, /* standby geometry 7 -> 10 */
    {0x0275b7c0u, 0x0f2a00aau, 0x0f2a0020u}, /* standby geometry 7 -> 10 */
    {0x0275b7c4u, 0x00100444u, 0x000405b0u}, /* standby geometry 7 -> 10 */
    {0x0275b7c8u, 0x00030009u, 0x00030003u}, /* standby geometry 7 -> 10 */
    {0x0275b7dcu, 0x04dc2e00u, 0x05d00f80u}, /* standby geometry 8 -> 10 */
    {0x0275b7e0u, 0x00880010u, 0x00100010u}, /* standby geometry 8 -> 10 */
    {0x0275b7e4u, 0x04540f30u, 0x05c00f30u}, /* standby geometry 8 -> 10 */
    {0x0275b7e8u, 0x00880000u, 0x00100000u}, /* standby geometry 8 -> 10 */
    {0x0275b7ecu, 0x04540f50u, 0x05c00f50u}, /* standby geometry 8 -> 10 */
    {0x0275b7f0u, 0x00980010u, 0x00200010u}, /* standby geometry 8 -> 10 */
    {0x0275b7f4u, 0x04440f2fu, 0x05b00f2fu}, /* standby geometry 8 -> 10 */
    {0x0275b7f8u, 0x00980013u, 0x00200013u}, /* standby geometry 8 -> 10 */
    {0x0275b7fcu, 0x04440f2au, 0x05b00f2au}, /* standby geometry 8 -> 10 */
    {0x0275b800u, 0x00090010u, 0x00030004u}, /* standby geometry 8 -> 10 */
    {0x0275b814u, 0x2e000010u, 0x0f800010u}, /* standby geometry 9 -> 10 */
    {0x0275b81cu, 0x0f30017cu, 0x0f300010u}, /* standby geometry 9 -> 10 */
    {0x0275b820u, 0x00000454u, 0x000005c0u}, /* standby geometry 9 -> 10 */
    {0x0275b824u, 0x0f50017cu, 0x0f500010u}, /* standby geometry 9 -> 10 */
    {0x0275b828u, 0x00100454u, 0x001005c0u}, /* standby geometry 9 -> 10 */
    {0x0275b82cu, 0x0f2f018cu, 0x0f2f0020u}, /* standby geometry 9 -> 10 */
    {0x0275b830u, 0x00130444u, 0x001305b0u}, /* standby geometry 9 -> 10 */
    {0x0275b834u, 0x0f2a018cu, 0x0f2a0020u}, /* standby geometry 9 -> 10 */
    {0x0275b838u, 0x00100444u, 0x000405b0u}, /* standby geometry 9 -> 10 */
    {0x0275b83cu, 0x00030009u, 0x00030003u}, /* standby geometry 9 -> 10 */
    {0x0283f054u, 0x0000002fu, 0x00000032u}, /* standby sensor mode, request 111 */
    {0x0283f058u, 0x00000030u, 0x00000032u}, /* standby sensor mode, request 112 */
    {0x0283f05cu, 0x00000031u, 0x00000032u}, /* standby sensor mode, request 113 */
    {0x0283f060u, 0x00000031u, 0x00000032u}, /* standby sensor mode, request 114 */
    {0x0283f064u, 0x00000031u, 0x00000032u}, /* standby sensor mode, request 115 */
    {0x0283f068u, 0x00000031u, 0x00000032u}, /* standby sensor mode, request 116 */
    {0x0283f06cu, 0x00000031u, 0x00000032u}, /* standby sensor mode, request 117 */
    {0x0283f070u, 0x00000031u, 0x00000032u}, /* standby sensor mode, request 118 */
    {0x0283f074u, 0x00000031u, 0x00000032u}, /* standby sensor mode, request 119 */
    {0x0283f078u, 0x00000031u, 0x00000032u}, /* standby sensor mode, request 120 */
    {0x0283f07cu, 0x00000031u, 0x00000032u}, /* standby sensor mode, request 121 */
