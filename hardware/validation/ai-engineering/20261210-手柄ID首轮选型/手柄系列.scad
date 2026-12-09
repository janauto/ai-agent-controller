// Wired grip ID trials. Dimensions in mm. OpenSCAD with Manifold renderer.
// A: forward brow. B: round palm support. C: compact straight-sided grip.
variant = "A";        // [A,B,C]
part = "assembly";    // [assembly,main,lid,panel,L,R,V,S,carrier,pcb_reference]
print_pose = false;
travel = 0;           // Motion study, range 0..0.36
$fn=48;

H = variant=="A" ? 123 : variant=="B" ? 127 : 118;
tilt = variant=="A" ? 12 : variant=="B" ? 8 : 6;
expo = variant=="A" ? 2.65 : variant=="B" ? 2.2 : 3.5;
split = 8.7;
wall = 2.7;
board_z = 4.4;
board_y = -6;
// Height fraction, half-width, palm edge Y, finger edge Y.
// End stations form the heel bevel and radius around the sloped crown.
A=[[0,19,-26,20],[.021,20.8,-28,22],[.11,21,-28.5,22.6],[.33,19.8,-27,19.9],
   [.53,18.6,-25.6,19.6],[.66,18.2,-25,20.6],[.755,17.7,-24,16.3],
   [.792,18,-23.7,16.5],[.838,19.3,-23.3,23.0],[.90,21.2,-22.6,34.3],
   [.95,21.5,-21.8,35.1],[.978,20.8,-21.4,34.0],[1,18.7,-19.7,32]];
B=[[0,19.8,-28,17],[.024,22,-30.2,19.8],[.13,23.1,-32.8,22.8],[.32,23.5,-33,24.2],
   [.51,21.5,-30.3,22.2],[.65,20,-27.2,21.3],[.755,19.3,-24.8,19.5],
   [.80,19.5,-24,20.3],[.87,20.7,-23.7,25.6],[.929,22,-23.8,29.5],
   [.966,21.8,-23.3,29.1],[.985,20.4,-22.2,28.0],[1,17.8,-19.6,25.4]];
C=[[0,17,-25,17],[.024,18.6,-26.7,19],[.15,18.7,-26.5,19.7],[.35,18.4,-26.2,19.1],
   [.55,17.4,-25.8,18.3],[.68,17,-25.8,18.8],[.77,17.3,-25.8,17.7],
   [.818,18.2,-25.5,19.8],[.875,19.3,-25.1,27.1],[.94,19.7,-24.4,28.4],
   [.977,19.5,-23.7,28.3],[1,17.3,-21.4,26.2]];
profile=variant=="A"?A:variant=="B"?B:C;
function clamp(v,a,b)=min(b,max(a,v));
function delta(i,k)=(profile[i+1][k]-profile[i][k])/(profile[i+1][0]-profile[i][0]);
function tangent(i,k)=i==0?delta(0,k):i==len(profile)-1?delta(i-1,k):
    let(a=delta(i-1,k),b=delta(i,k)) a*b<=0?0:2*a*b/(a+b);
function profile_at(h,k,i=0)=h>profile[i+1][0] && i<len(profile)-2?profile_at(h,k,i+1):
    let(dx=profile[i+1][0]-profile[i][0],t=clamp((h-profile[i][0])/dx,0,1))
    (2*t*t*t-3*t*t+1)*profile[i][k]+(t*t*t-2*t*t+t)*tangent(i,k)*dx+
    (-2*t*t*t+3*t*t)*profile[i+1][k]+(t*t*t-t*t)*tangent(i+1,k)*dx;
function power(v,p)=sign(v)*pow(abs(v),p);
function smooth(t)=let(x=clamp(t,0,1)) x*x*(3-2*x);
segments=72;
layers=68;
function ring_pt(f,i,inner)=let(
    h=inner?(wall+(H-2*wall)*f)/H:f,
    cut=inner?wall:0,
    x=profile_at(h,1)-cut, lo=profile_at(h,2)+cut, hi=profile_at(h,3)-cut,
    angle=360*i/segments, y=(lo+hi)/2+(hi-lo)/2*power(sin(angle),2/expo)
) [x*power(cos(angle),2/expo),y,H*h-tan(tilt)*(y-4)*smooth((h-.80)/.17)];
module skin(inner=false){
    pts=[for(j=[0:layers],i=[0:segments-1])ring_pt(j/layers,i,inner)];
    faces=concat([[for(i=[0:segments-1])i]],
        [for(j=[0:layers-1],i=[0:segments-1]) each
            let(a=j*segments+i,b=j*segments+(i+1)%segments,c=a+segments,d=b+segments)
            [[a,c,d],[a,d,b]]],
        [[for(i=[segments-1:-1:0])layers*segments+i]]);
    polyhedron(pts,faces,convexity=12);
}
module slab(x0,x1){ translate([x0,-60,-20]) cube([x1-x0,120,185]); }
module box(w,d,z0,z1){translate([-w/2,-d/2,z0])cube([w,d,z1-z0]);}
module roundbox(w,d,r,z0,z1){
    linear_extrude_at(z0,z1) offset(r=r) square([w-2*r,d-2*r],center=true);
}
module linear_extrude_at(a,b){translate([0,0,a]) linear_extrude(height=b-a)children();}
module xpin(y,z,x0,x1,diam){translate([x0,y,z])rotate([0,90,0])cylinder(h=x1-x0,d=diam);}
module pin(x,y,z0,z1,diam){translate([x,y,z0])cylinder(h=z1-z0,d=diam);}
module yz_prism(x0,x1){multmatrix([[0,0,1,x0],[1,0,0,0],[0,1,0,0],[0,0,0,1]])
    linear_extrude(height=x1-x0)children();}
function ctrl(k)=k=="L" || k=="R"?let(y=k=="L"?-6.0:13.2)
    [-3.7,y,H-tan(tilt)*(y-4),-tilt]:
    let(f=k=="V"?.701:.531) [-3.7,profile_at(f,3)-.12,H*f,-90];
module at_key(k){a=ctrl(k);translate([a[0],a[1],a[2]])rotate([a[3],0,0])children();}
names=["L","R","V","S"];
// Removable 6 x 3.5 mm SKHL carrier. The switch's mounting face is z=-8.30.
module carrier(){
    difference(){
        union(){
            roundbox(16.6,8.2,1.15,-10.05,-8.30);
            for(v=[-2.63,2.63])translate([0,v,-8.31]) box(7.3,1.15,0,1.55);
            for(u=[-1,1]) translate([u*6.60,0,-8.31]) box(1.6,3.0,0,5.58);
        }

        for(u=[-3.25,3.25])pin(u,0,-11,-7,1.55);
    }
}
// A flange below the guide retains each key. Nominal free travel to the
// switch is 0.08 mm, flange travel to the carrier stops about 0.36 mm.
module cap(k){
    difference(){
        union(){
            roundbox(13.1,7.7,2.45,-1.50,1.05);
            roundbox(12.55,7.15,2.2,1.04,1.48);
            roundbox(15.15,9.55,2.7,-2.37,-1.48);
            pin(0,0,-3.92,-2.35,2.8);
        }
        if(k=="V")translate([0,0,4.28])sphere(r=3.23);
        if(k=="L"||k=="R")for(u=k=="L"?[0]:[-1.15,1.15])
            translate([u,0,0])roundbox(.65,3.6,.29,1.13,1.8);
        if(k=="S")for(u=[-2.0,0,2.0])translate([u,0,0])roundbox(.55,2.6,.24,1.16,1.8);
    }
}
module key_mount(){
    union(){
        roundbox(20.4,13.15,3.6,-4.5,0);
        // Slide rails are open on +X, accessible when the side cover is off.
        for(sign_v=[-1,1]){
            translate([0,sign_v*5.05,0])box(18.1,1.32,-11.35,-1.60);
            translate([0,sign_v*4.16,0])box(18.1,2.02,-11.35,-10.26);
            translate([0,sign_v*4.16,0])box(18.1,2.02,-8.10,-6.86);
        }
        translate([-9.13,0,0])box(1.20,10.45,-10.65,-7.25);
    }
}
module key_cut(){
    roundbox(14.0,8.6,2.9,-1.43,10);
    roundbox(15.95,10.35,3.0,-3.10,-1.40);
    translate([-8.48,-4.31,-10.25])cube([24,8.62,2.14]);
    translate([-8.48,-3.51,-8.12])cube([24,7.02,5.54]);
    translate([-8.48,-2.1,-13.95])cube([24,4.2,3.71]);
}
// Space for sliding a wired cartridge in from the service side.
// This subtraction occurs before adding the rail geometry.
module service_channel(){
    translate([.25,-4.31,-10.25])cube([15,8.62,2.14]);
    translate([.25,-3.70,-8.11])cube([15,7.4,5.52]);
    translate([.25,-2.1,-13.95])cube([15,4.2,3.71]);
}
module lid_fingers(){
    intersection(){
        scale([.97,1,1])skin();
        union(){for(k=names)at_key(k)
            translate([8.58,-1.35,-10.0])cube([28,2.70,1.6]);}
    }
}
// Milling a shallow flat below each button keeps the moving edge clear
// even where the skin curves back toward the trigger.
module key_flat(){roundbox(18.7,12.0,3.5,0,11);}
mount_yz=[[-7+board_y,board_z+14.5],[7+board_y,board_z+14.5],[board_y,board_z+72.5001]];
// Board X=5,19,12 maps to Y=source X-12 + board_y.
lid_yz=[[13,15],[-21.7,.405*H],[20.25,.889*H]];
mic_y=4.7103-12+board_y;
mic_z=board_z+68.5001;
module supports(){
    for(q=mount_yz)xpin(q[0],q[1],-38,0,5.6);
    for(q=lid_yz)xpin(q[0],q[1],-38,38,5.8);
    xpin(mic_y,mic_z,-38,-.55,5.5);
}
module holes(){
    for(q=mount_yz)xpin(q[0],q[1],-7,.03,1.65);
    for(q=lid_yz){
        xpin(q[0],q[1],split-6.5,split+.09,1.65);
        xpin(q[0],q[1],split+.09,40,2.35);
        xpin(q[0],q[1],split+3.0,40,4.40);
    }
    xpin(mic_y,mic_z,-40,.3,2.35);
    // USB-C corridor for the plug overmold (Y is the long dimension).
    translate([-1.68,board_y,0]) roundbox(8.2,14.0,2.0,-1.0,5.25);
}
// Rounded transition around each finger key. Extend its skin over the
// side-loading slots, but leave those slots open below it for assembly.
module finger_bed(){
    hull(){
        translate([1.25,0,0])roundbox(33.8,20.0,8.0,-5.30,-5.25);
        translate([2.2,0,0])roundbox(31.7,17.6,6.5,-1.60,-1.55);
        translate([2.2,0,0])roundbox(29.6,15.1,5.5,-.76,-.71);
        translate([0.8,0,0])roundbox(23.0,13.2,4.7,-.29,-.24);
    }
}
module shell(){
    difference(){
        union(){
            difference(){skin();skin(true);for(k=names)at_key(k){key_flat();service_channel();}}
            intersection(){scale([.97,1,1])skin();supports();}
            for(k=names)at_key(k)key_mount();
            for(k=["V","S"])at_key(k)difference(){
                finger_bed();service_channel();key_flat();
            }
        }
        holes();
        for(k=names)at_key(k)key_cut();
    }
}
// Rounded spline silhouette of the dark side inlay, expressed in local Y/Z.
// The inserts follow the actual body face and sit in shallow adhesive pockets.
function curve_point(a,b,c,d,t)=.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t);
grip_loop=variant=="A"?[[-14,.118],[-2,.142],[7,.225],[10,.383],[7,.52],[.8,.68],[-6,.768],[-10.8,.738],[-15.4,.60],[-18.0,.40],[-18.0,.22]]:
    variant=="B"?[[-17,.105],[-4,.113],[6.2,.18],[9.2,.32],[7.7,.48],[3,.62],[-4.7,.72],[-11,.731],[-17.7,.64],[-22.1,.43],[-22,.23]]:
    [[-14,.127],[1,.142],[6.2,.20],[6.6,.37],[4.6,.55],[.2,.69],[-5.2,.737],[-11.5,.707],[-15.2,.54],[-16.8,.33]];
module pad_mask(gap){
    n=len(grip_loop);
    yz_prism(split+.20,40) offset(delta=gap)
        polygon([for(i=[0:n-1],j=[0:7]) let(q=curve_point(grip_loop[(i+n-1)%n],grip_loop[i],
                  grip_loop[(i+1)%n],grip_loop[(i+2)%n],j/8)) [q[0],H*q[1]]]);
}
module inlay_band(depth,gap,outer=0){
    intersection(){difference(){translate([outer,0,0])skin();translate([-depth,0,0])skin();} pad_mask(gap);}
}
// Insert each cap from the open right side 3.6 mm below rest, then lift
// it into its guide. Keep this route in the main frame only.
module cap_service(){
    roundbox(15.95,10.35,3,-6.18,-1.4);
    translate([-7.83,-4.98,-6.18])cube([25.0,9.96,1.32]);
    translate([-7.0,-4.10,-5.32])cube([25.0,8.20,3.42]);
    translate([-2.0,-1.68,-7.85])cube([19.0,3.36,2.75]);
}
module main_body(){
    difference(){
        union(){
            intersection(){shell();slab(-45,split);}
            for(q=lid_yz)xpin(q[0],q[1],split-.1,split+.86,3.95);
        }
        for(q=lid_yz)xpin(q[0],q[1],split-6.5,split+.96,1.65);
        for(k=names)at_key(k)cap_service();
    }
}
module cover(){
    difference(){
        union(){intersection(){shell();slab(split+.20,45);}lid_fingers();}
        inlay_band(1.38,.23,2.5);
        for(q=lid_yz)xpin(q[0],q[1],split+.1,split+1.08,4.42);
    }
}
module inlay(){difference(){inlay_band(1.15,0);holes();}}
module pcm_ref(){import("PCBA_reference.stl",convexity=12);}
module view_model(){
    color(variant=="A"?"Ivory":variant=="B"?"DarkSeaGreen":"LightSkyBlue")main_body();
    color(variant=="A"?"Ivory":variant=="B"?"DarkSeaGreen":"LightSkyBlue")cover();
    color("DarkSlateGray")inlay();
    for(k=names)at_key(k){color("DimGray")translate([0,0,-travel])cap(k);color("LightSteelBlue")carrier();}
    %pcm_ref();
}
if(part=="spec")echo([H,tilt,split,wall,[for(k=names)ctrl(k)],mount_yz,lid_yz,mic_y,mic_z,board_z,board_y]);
else if(part=="assembly")view_model();
else if(part=="main") {main_body();}
else if(part=="lid") {cover();}
else if(part=="panel") {if(print_pose)rotate([0,-90,0])inlay();else inlay();}
else if(part=="carrier")carrier();
else if(part=="pcb_reference")pcm_ref();
else if(print_pose) rotate([180,0,0])cap(part); else cap(part);
