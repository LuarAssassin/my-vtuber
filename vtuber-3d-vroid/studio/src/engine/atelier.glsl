// Linear-light cel shading. modelMm is deformed in bind space so the painted
// areas stay attached to the same point during blinks, turns and lip sync.
vec3 P=modelMm;
vec3 N=normalize(normal);
vec3 V=normalize(vViewPosition);
vec3 pigment=diffuseColor.rgb;
float lightDot=dot(N,normalize(vec3(-.44,.61,.73)));
float facing=saturate(abs(dot(N,V)));
float edge=pow(1.-facing,2.2);
float cool=smoothstep(.09,.95,-N.x);
float warm=smoothstep(.14,.95,N.x);
float smile=expression.x;
vec3 paint=pigment;
vec3 rimHue=vec3(.056,.102,.19)*cool+vec3(.092,.049,.085)*warm;
float nearProfile=1.-smoothstep(.01,.13,facing);

#ifdef STYLE_PORCELAIN
  float shade=1.-smoothstep(-.45,.04,lightDot);
  vec2 uv=vMapUv;
  float midFace=spot((uv-vec2(.5,.717))/vec2(.102,.114));
  shade*=1.-.88*midFace;
  vec2 cheek=(vec2(abs(uv.x-.5),uv.y)-vec2(.151,.639))/vec2(.084,.047);
  float flush=spot(cheek);
  float forehead=exp(-pow(abs(uv.x-.5)*3.75,4.))*bell((uv.y-.458)*14.);
  float band=smoothstep(1420.,1470.,P.y+6.*cos(P.x*.17))*smoothstep(18.,76.,P.z);
  float tuft=min(min(1402.+1.6*abs(P.x-9.+.44*(P.y-1400.)),1411.+2.3*abs(P.x+17.)),
                 min(1413.+1.72*abs(abs(P.x-2.)-29.),1413.+1.14*abs(abs(P.x-4.)-59.)));
  float bangs=smoothstep(tuft-5.,tuft+6.,P.y)*smoothstep(35.,69.,P.z);
  paint*=mix(vec3(1.035,1.019,1.014),vec3(.99,.795,.807),shade);
  paint*=1.-vec3(.006,.116,.09)*max(forehead,band)-vec3(0.,.2,.143)*smile*flush;
  paint*=1.-vec3(.049,.196,.173)*bangs;
  paint*=1.-vec3(.014,.084,.079)*smoothstep(36.,72.,abs(P.x))*smoothstep(42.,86.,P.z);
  float freckles=spot((cheek-vec2(.205,.022))/vec2(.046,.069))+
                 .58*spot((cheek-vec2(.353,.013))/vec2(.023,.04));
  paint+=vec3(.122,.118,.093)*freckles;
  paint+=vec3(.052,.029,.019)*edge;
  paint+=vec3(.026,.027,.016)*spot((cheek-vec2(-.27,-.026))/vec2(.34,.23));
  paint*=1.-.093*nearProfile*ink*(1.-midFace);
  // The ear islands are tucked beside the forehead at the top of the UVs.
  if(uv.y<.21 && abs(uv.x-.5)>.27) {
    vec2 local=vec2(abs(uv.x-.5)-.411,uv.y-.079);
    float concha=spot((local+vec2(.01,.008))/vec2(.046,.023));
    float helix=length((local+vec2(.009,.002))/vec2(.06,.039));
    float arc=bell((helix-.99)/.24)*smoothstep(-.039,.011,local.y-local.x*.27);
    paint=mix(vec3(1.006,.83,.747),vec3(.804,.394,.366),.72*arc+.67*concha);
    paint+=vec3(.024,.073,.061)*spot((local+vec2(.019,-.006))/vec2(.028,.011));
  }
#endif

#ifdef STYLE_THROAT
  // Both the original neck and the new neckline sample a common field.
  float shadow=smoothstep(1250.,1333.,P.y+6.*cos(P.x*.04));
  float underChin=smoothstep(1277.,1329.,P.y)*smoothstep(-22.,32.,P.z);
  float side=smoothstep(30.,65.,abs(P.x))*(1.-smoothstep(1250.,1290.,P.y));
  paint=mix(vec3(.978,.798,.714),vec3(.77,.48,.456),shadow*.88+underChin*.54);
  paint*=1.-vec3(.054,.12,.094)*side;
  float clavicle=1241.7+10.28*(1.-exp(-abs(P.x)/21.));
  float taper=smoothstep(1.,12.,abs(P.x))*(1.-smoothstep(25.,46.,abs(P.x)))*smoothstep(37.,60.,P.z);
  paint*=1.-vec3(.04,.115,.123)*bell((P.y-clavicle)/1.37)*taper;
  paint+=vec3(.034,.021,.018)*bell((P.y-clavicle+2.15)/1.55)*taper;
  paint*=1.-vec3(.024,.051,.05)*spot(vec2(P.x*.126,(P.y-1248.)*.205));
  paint+=vec3(.025,.018,.013)*edge;
  #ifdef USE_COLOR
    paint*=mix(vec3(1.),vColor.rgb,.74);
  #endif
#endif

#ifdef STYLE_SKIN
  paint*=mix(vec3(.89,.72,.71),vec3(1.02,.98,.986),smoothstep(-.38,.25,lightDot));
  float flush=smoothstep(553.,685.,abs(P.x));
  paint*=1.-vec3(.004,.096,.071)*flush;
  paint*=1.-vec3(.021,.104,.094)*bell((abs(P.x)-627.)*.073)*flush;
  #ifdef MAT_Skin
    // Co-ordinates are tied to the unposed hand. Warmth follows a bent
    // knuckle rather than sliding across it as the wrist rotates.
    float finger=abs(P.x)-612.;
    float palmar=1.-smoothstep(1228.,1242.,P.y);
    float metacarpal=spot(vec2((finger+24.)/28.,(P.z-21.)/32.));
    float pads=bell((finger-31.)*.15)+.8*bell((finger-51.)*.19);
    float thumb=spot(vec2((finger+31.)/16.,(P.z-47.)/18.));
    float wrist=1.-smoothstep(542.,568.,abs(P.x));
    float warmth=.68*metacarpal*palmar+.72*thumb+.62*pads+.5*edge;
    paint*=1.-vec3(.024,.157,.121)*warmth-vec3(.21,.31,.27)*wrist;
    paint+=vec3(.042,.022,.018)*pow(max(0.,dot(N,normalize(vec3(-.44,.7,.91)))),13.);
  #endif
#endif

#ifdef STYLE_OBSIDIAN
  vec2 uv=vec2((fract(2.*vMapUv.x)-.5)*4.75,(vMapUv.y-.506)*3.62);
  // The catchlight sits on the cornea. The smaller reflection moves a little
  // in response to eye rotations and the camera, independently of the iris.
  vec2 glint=uv-vec2(.28,.44)+.11*expression.yz+.12*(N.xy-V.xy);
  float irisRadius=length(uv);
  float radialAngle=atan(uv.y,uv.x);
  float breakUp=.54+.46*smoothstep(-.75,.86,sin(radialAngle*21.1+1.4));
  vec2 spec=uv-vec2(-.354,-.24)+.068*expression.yz;
  paint+=vec3(.87,.886,.91)*(spot(spec/vec2(.167,.14))+.44*spot(spec/vec2(.038,.289))+.36*spot(spec/vec2(.265,.029)));
  paint+=vec3(.245,.49,.65)*spot(glint/vec2(.139,.074));
  paint+=vec3(.069,.086,.142)*spot((uv-vec2(.16,-.302))/vec2(.46,.095));
  paint+=vec3(.078,.138,.135)*bell((irisRadius-.676)/.055)*breakUp*smoothstep(.27,.58,uv.y);
  paint+=vec3(.034,.051,.109)*spot((uv-vec2(.12,.076))/vec2(.72,.25));
  paint+=vec3(.275,.19,.114)*spot((uv-vec2(-.28,.54))/vec2(.071,.048));
  paint+=vec3(.034,.047,.071)*spot((glint-vec2(-.17,.13))/vec2(.11,.036));
  paint+=vec3(.039,.046,.09)*spot((uv-vec2(-.34,-.243))/vec2(.315,.276));
  paint*=1.-.21*(1.-smoothstep(-.71,-.05,uv.y));
  paint*=1.-.33*smoothstep(.79,.99,irisRadius);
#endif
#ifdef STYLE_CATCHLIGHT
  paint*=mix(1.09,.92,smoothstep(-.05,.05,P.x*.001));
#endif
#ifdef STYLE_MOUTH
  float gap=max(.58,lips.x-lips.y);
  float x=abs(P.x+oralView.x*(97.-P.z))/max(7.,9.+gap*.44+smile*6.);
  float v=(lips.x-P.y-oralView.y*(97.-P.z))/gap;
  float inner=smoothstep(.81,5.,gap);
  float curved=v-.24*x*x;
  vec3 cavity=mix(vec3(.083,.009,.028),vec3(.228,.027,.051),smoothstep(.05,.72,v));
  float tongue=smoothstep(.285,.702,curved)*inner*(1.-.54*smoothstep(.65,1.08,x));
  vec3 rose=mix(vec3(.525,.081,.121),vec3(.859,.221,.235),smoothstep(.41,.88,curved));
  rose+=vec3(.082,.055,.041)*spot(vec2(x/.57,(curved-.737)/.12));
  paint=mix(cavity,rose,tongue);
  float tooth=(1.-smoothstep(.119,.162,v+(.085+.102*smile)*x*x))*smoothstep(7.,12.,gap);
  vec3 pearl=mix(vec3(.94,.752,.662),vec3(.57,.282,.298),smoothstep(.23,.73,x));
  paint=mix(paint,pearl,tooth*(1.-smoothstep(.35,.76,x))*(1.-oralView.z));
#endif

#ifdef STYLE_HAIR
  float diffuse=smoothstep(-.29,.58,lightDot);
  float tip=1.-smoothstep(941.,1260.,P.y);
  float under=smoothstep(1230.,1370.,P.y)*(1.-smoothstep(-98.,8.,P.z));
  float crown=smoothstep(1512.,1568.,P.y);
  vec3 value=mix(vec3(.453,.455,.641),vec3(1.024,1.066,1.09),diffuse);
  paint*=value*(1.-under*.236);
  paint*=vec3(.786,.835,.966);
  paint=mix(paint,paint*vec3(.964,1.239,1.15)+vec3(.012,.025,.039),tip);
  paint+=vec3(.038,.04,.078)*crown;
  float lightArc=P.y-1471.+.0024*P.x*P.x+.088*P.x+3.6*sin(P.x*.162)+.034*(P.z-78.);
  float beam=bell(lightArc/16.);
  float streak=bell(lightArc/3.45)*smoothstep(-.4,.69,sin(P.x*.27+P.y*.047)+.61*cos(P.x*.51));
  float key=smoothstep(-.25,.72,lightDot)*smoothstep(.07,.51,facing);
  float forwardArc=.42+.58*smoothstep(-55.,69.,P.z);
  paint+=vec3(.054,.095,.162)*key*(beam+1.29*streak)*forwardArc;
  float root=max(smoothstep(1481.,1518.,P.y),
                 smoothstep(1444.,1494.,P.y)*smoothstep(30.,84.,-P.z));
  vec3 scalp=normalize((P-vec3(3.,1434.,-8.))/vec3(104.,126.,125.));
  float stroke=.5+.5*cos(43.*atan(P.z+3.,P.x-4.)+P.y*.024);
  vec3 blendedRoot=vec3(.059,.099,.248)*(.85-.49*scalp.x+.26*scalp.z+.092*stroke);
  paint=mix(paint,blendedRoot,root*.96);
  #ifndef MAT_Braid
    float over=smoothstep(1450.,1510.,P.y)*smoothstep(40.,79.,abs(P.x));
    paint*=1.-.12*over;
    #if defined(MAT_Silk) || defined(MAT_Fringe) || defined(MAT_Starlight)
      float fold=vMapUv.x;
      float line=bell((fold-.147)*34.)+.48*bell((fold-.763)*84.);
      float gleam=bell((P.y-1384.-.15*P.x)/27.)+.68*bell((P.y-1130.-.23*P.x)/56.);
      paint+=vec3(.026,.055,.087)*line*(.156+gleam)*(.35+.65*key);
      paint*=1.-.18*bell((fold-.994)*16.)*(1.-root);
      paint+=vec3(.024,.051,.082)*gleam*key*smoothstep(-63.,60.,P.z);
      float arc=lightArc+4.8*sin(fold*3.34)+sin(fold*9.4)*.63;
      float breakBand=bell((P.x+19.)/18.)+.37*bell((P.x-51.)/23.);
      float wedge=bell(arc*.24)*smoothstep(.15,.31,fold)*(1.-smoothstep(.32,.62,fold))
                  *breakBand*smoothstep(41.,83.,P.z);
      float shine=bell((fold-.195)*72.)*.46+bell((fold-.779)*35.)*.23;
      paint+=vec3(.078,.163,.196)*key*(.73*wedge+shine*bell(arc/18.))*forwardArc;
      paint+=vec3(.075,.161,.231)*shine*gleam;
      paint+=vec3(.014,.061,.091)*bell((fold-.31)*3.8)*bell((P.y-1070.-.17*P.x)*.012);
    #endif
  #else
    paint*=.76+.52*diffuse;
    paint+=vec3(.092,.151,.166)*pow(max(0.,dot(N,normalize(vec3(-.21,.7,.68)))),8.);
  #endif
  float claspAO=spot((P.xy-vec2(76.,1462.))/vec2(10.5,13.8))*smoothstep(43.,73.,P.z);
  paint*=1.-.61*claspAO;
  paint+=edge*rimHue*1.68*(1.-root*.61);
  paint+=vec3(.022,.071,.116)*mix(cool,smoothstep(.35,.91,-scalp.x),root)*night;
  paint+=vec3(.129,.063,.073)*mix(warm*warm*warm,smoothstep(.42,.97,scalp.x),root)*night;
  paint+=vec3(.022,.042,.062)*tip;
  paint*=1.-.246*nearProfile*ink*(1.-root*.8);
#endif

#ifdef STYLE_TEXTILE
  float key=smoothstep(-.35,.58,lightDot);
  paint*=mix(vec3(.547,.557,.69),vec3(1.016,.992,.998),key);
  paint+=rimHue*edge*.82+night*vec3(.009,.017,.023)*cool;
  #ifdef MAT_Ivory
    float shoulder=smoothstep(83.,147.,abs(P.x))*bell((P.y-1254.)*.014);
    paint+=night*vec3(.044,.081,.139)*edge*cool*shoulder;
    paint+=night*vec3(.061,.029,.055)*edge*warm*shoulder;
  #endif
  #if defined(MAT_Tie) || defined(MAT_TieWinter) || defined(MAT_Bandeau) || defined(MAT_Rib)
    float shine=pow(max(0.,dot(N,normalize(vec3(-.35,.476,.836)))),17.);
    paint+=vec3(.036,.068,.114)*shine;
    paint*=1.-.62*spot(vec2(P.x/23.,(P.y-1124.)/22.));
  #endif
  paint*=1.-.36*ink*nearProfile;
#endif
#ifdef STYLE_JEWEL
  float reflection=.5+.5*sin(9.*N.y-4.*N.x+3.);
  float white=pow(max(dot(N,normalize(vec3(-.32,.42,.84))),0.),24.);
  paint*=.48+.54*reflection+.18*lightDot;
  paint+=vec3(.44,.46,.49)*white+vec3(.049,.079,.13)*edge;
  paint*=mix(.68,1.,smoothstep(1200.,1370.,P.y));
  #ifdef MAT_Sapphire
    paint=pigment*(.44+.87*reflection)+vec3(.012,.25,.43)*smoothstep(.05,.59,-N.y)+white*.32;
  #endif
#endif
if(starlight.w>.001){
  vec3 toLight=starlight.xyz-litPoint;
  float d2=dot(toLight,toLight);
  vec3 ray=mat3(viewMatrix)*toLight*inversesqrt(max(d2,1e-8));
  float halo=starlight.w*(.24+.76*max(0.,dot(ray,N)))/(1.+d2*272.);
  paint+=halo*vec3(.124,.391,.707)*(.65+.35*edge);
}
outgoingLight=mix(pigment,paint,portrait)*tint;
