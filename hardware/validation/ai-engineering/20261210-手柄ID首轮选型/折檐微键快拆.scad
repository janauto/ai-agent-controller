// A / micro tactile grip. All lengths in mm. OpenSCAD Manifold.
part="assembly"; // [assembly,main,lid,grip,L,R,V,S,spec,contact_bar]
show_board=true;
// Validation pose only. Printable parts use the free state.
plunger_adjust=0; // positive extends the printed cap toward the switch (nominal 0)
board_fit=0; // 0 free, otherwise assembled board thickness in mm
latch_press=0; // inward travel of the free end in mm
$fn=48;
H = 123;
tilt = 12;
expo = 2.65;
split = 5.8;
wall = 2.7;
board_z = 4.4;
board_y = -6;
// Height fraction, half-width, palm edge Y, finger edge Y.
// End stations form the heel bevel and radius around the sloped crown.
A=[[0,19,-26,20],[.021,20.8,-28,22],[.11,21,-28.5,22.6],[.33,19.8,-27,19.9],
   [.53,18.6,-25.6,19.6],[.66,18.2,-25,20.6],[.755,17.7,-24,16.3],
   [.792,18,-23.7,16.5],[.838,19.3,-23.3,23.0],[.90,21.2,-22.6,34.3],
   [.95,21.5,-21.8,35.1],[.978,20.8,-21.4,34.0],[1,18.7,-19.7,32]];
profile=A;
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

names=["L","R","V","S"];
function ctrl(k)=k=="L"||k=="R"?let(y=k=="L"?-6:13.2)
    [split+.1,y,H-tan(tilt)*(y-4),-tilt]:
    let(f=k=="V"?.684:.520) [split+.1,profile_at(f,3)-.48,H*f,-90];
module at_key(k){a=ctrl(k);translate([a[0],a[1],a[2]])rotate([a[3],0,0])children();}
function keyw(k)=k=="L"||k=="R"?7.6:7.2;
function keyd(k)=k=="L"||k=="R"?3.8:3.6;
module keycap(k) {
    difference(){
        union(){
            roundbox(keyw(k),keyd(k),1.72,-.82,.52);
            roundbox(keyw(k)-.32,keyd(k)-.32,1.5,.48,.68);
            roundbox(10.30,6.25,1.87,-1.56,-.80);
            pin(0,0,-1.78-plunger_adjust,-1.54,2.1);
        }
        if(k=="V")translate([0,0,3.93])sphere(r=3.47);
        if(k=="R"||k=="S")for(x=[-.95,.95])translate([x,0,0])roundbox(.52,1.8,.24,.43,.9);
    }
}
// The plastic case rests on the -6.16 shelf. Its 4.3 mm stem ends at -1.86.
// Formed terminal legs and wire tail each have a dedicated open escape.
module key_socket(k){
    hull(){roundbox(15.7,12.3,4.4,-8.10,-7.92);roundbox(13.6,9.6,3.9,-.25,-.08);}
}
module socket_cut(k){
    roundbox(keyw(k)+.6,keyd(k)+.6,1.98,-.78,13);
    roundbox(10.95,6.9,2.05,-1.98,-.75);
    roundbox(4.4,3.35,1.19,-3.23,-1.9);
    box(6.46,3.9,-6.16,-2.54);
    box(9.25,2.55,-15,-4.86);
    // Remove protruding body skin only directly around the cap.
    roundbox(keyw(k)+1.65,keyd(k)+1.65,2.45,.02,14);
}
module finger_landing(){
    hull(){for(k=["V","S"])at_key(k){
       translate([-.8,0,0])roundbox(15.5,13.5,5,-5.2,-5.1);
       roundbox(12.9,9.7,3.8,-.60,-.52);
    }}
}
mount_yz=[[-13,18.9],[1,18.9],[-6,76.9001]];
guide_yz=[[13,13],[-21.4,57],[18.8,109]];
mic_y=-13.2897;mic_z=72.9001;
module chassis_bosses(){
    for(q=mount_yz)xpin(q[0],q[1],-38,0,5.1);
    for(q=guide_yz)xpin(q[0],q[1],-38,38,5.3);
    xpin(mic_y,mic_z,-38,-.55,5.5);
}
module ports(){
    xpin(mic_y,mic_z,-40,.25,2.35);
    translate([-1.68,-6,0])roundbox(8.2,14,2,-1,5.25);
}
module skin_with_pockets(){
    difference(){
        union(){
           difference(){skin();skin(true);}
           intersection(){skin();chassis_bosses();}
           finger_landing();
           for(k=names)at_key(k)key_socket(k);
        }
        ports();
        for(k=names)at_key(k)socket_cut(k);
    }
}
module follow_clasp(){
    intersection(){slab(-45,6.001);children();}
    intersection(){slab(6,45);multmatrix([[1,0,0,0],[-.66,1,0,3.96],[0,0,1,0],[0,0,0,1]])children();}
}
module latch_at(s){
    translate([0,s>0?17.00:-23.65,48])scale([1,s,1])follow_clasp()children();
}
// The longitudinal arm releases toward the inside when pressed through the window.
module clasp_arm(){
    translate([-4.6,-.82,-3.2])cube([21.5,1.36,6.4]);
    linear_extrude_at(-3.2,3.2)polygon([[-4.65,.46],[-2.45,1.85],[-.30,1.85],[-.30,.35]]);
}
module clasp_channel(){
    translate([-5.4,-2.65,-3.7])cube([19.9,3.6,7.40]);
    translate([-5.35,.86,-3.85])cube([5.4,12.0,7.7]);
    // Outside finger well widens toward the surface.
    hull(){translate([-5.4,1.7,-3.9])cube([5.6,.2,7.8]);translate([-7.9,6,-5])cube([9.5,6,10]);}
}
module clasp_anchors(){
    for(s=[-1,1])latch_at(s)intersection(){
        translate([13.4,-10,-4.3])cube([23,13,8.6]);
        // Skin limits are applied in the parent world coordinates.
        translate([0,-40,-30])cube([35,80,60]);
    }
}
module clasp_keepers(){
    for(s=[-1,1])latch_at(s)translate([-7,-2.1,-4.8])cube([13.2,4.65,9.6]);
}
module body_base(){
    difference(){
        union(){skin_with_pockets();intersection(){skin();union(){clasp_anchors();clasp_keepers();}}}
        for(s=[-1,1])latch_at(s)clasp_channel();
    }
}
module locating_peg(y,z){
    xpin(y,z,split-.1,split+1.3,3.25);
    translate([split+1.27,y,z])rotate([0,90,0])cylinder(h=.75,d1=3.25,d2=2.62);
}
// Bottom-side R7 pads in assembly Y/Z, in pin order. Fingers are independent.
contact_pads=[[0,79.7,-90],[3,79.7,-145],[3.1,71,180],[3.1,74,180],
              [3.2,64.1,180],[3.2,61.1,180],[-13.5,45.4,180],[-13.5,42.4,180]];
module at_contact(p){translate([0,p[0],p[1]])rotate([p[2],0,0])children();}
module wire_finger(p){
    // Two threading eyes retain a pre-tinned U bridge across the rounded nose.
    at_contact(p)difference(){
        union(){
            hull(){xpin(-8.9,0,-2.32,-1.20,2.18);xpin(-.1,0,-1.27,-.14,2.18);}
            hull(){xpin(-1.4,0,-1.27,-.14,2.18);xpin(1.4,0,-1.27,-.14,2.18);}
        }
        for(t=[-1.16,1.16])xpin(t,0,-3,.4,.95);
    }
}
module wire_anchor(p){
   intersection(){skin();at_contact(p) hull(){
      xpin(-9.6,0,-38,-1.42,2.35);xpin(-8.6,0,-38,-1.42,2.35);
   }}
}
module wire_array(){for(p=contact_pads){wire_finger(p);wire_anchor(p);}}
module main_body(){
    union(){
        intersection(){body_base();slab(-45,split);}
        wire_array();
        for(q=guide_yz)locating_peg(q[0],q[1]);
        for(q=mount_yz){
            xpin(q[0],q[1],-.12,1.67,1.72);
            translate([1.65,q[0],q[1]])rotate([0,90,0])cylinder(h=.43,d1=1.72,d2=1.27);
        }
    }
}
// Compliant axial pads on the removable lid press on the mounting annuli.
// Their open centres clear the dowels; each long beam bends in +X.
module board_spring(q,dir){
    y=q[0];z=q[1]; anchor_z=z+dir*(dir<0?10.0:12.5);
    takeup=board_fit>0?board_fit-1.10:0;
    difference(){
        union(){
          intersection(){skin();xpin(y,anchor_z,2.65,40,4.6);}
          hull(){xpin(y,anchor_z,2.65,3.85,4.25);xpin(y,z,1.93+takeup,3.13+takeup,4.2);}
          xpin(y,z,1.10+takeup,2.86+takeup,4.2);
        }
        xpin(y,z,.75,4.15,2.65);
    }
}
module lid_raw(){
    difference(){
        union(){
            intersection(){body_base();slab(split+.20,45);}
            for(s=[-1,1])latch_at(s)multmatrix([[1,0,0,0],[latch_press/19.1,1,0,-latch_press*14.5/19.1],[0,0,1,0],[0,0,0,1]])clasp_arm();
            for(i=[0:2])board_spring(mount_yz[i],i==2?-1:1);
        }
        for(q=guide_yz)xpin(q[0],q[1],split+.17,split+2.38,3.86);
    }
}
// Rounded spline silhouette of the dark side inlay, expressed in local Y/Z.
// The inserts follow the actual body face and sit in shallow adhesive pockets.
function curve_point(a,b,c,d,t)=.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t);
grip_loop=[[-14,.118],[-2,.142],[7,.225],[10,.383],[7,.52],[.8,.68],[-6,.768],[-10.8,.738],[-15.4,.60],[-18.0,.40],[-18.0,.22]];
module pad_mask(gap){
    n=len(grip_loop);
    yz_prism(split+.20,40) offset(delta=gap)
        polygon([for(i=[0:n-1],j=[0:7]) let(q=curve_point(grip_loop[(i+n-1)%n],grip_loop[i],
                  grip_loop[(i+1)%n],grip_loop[(i+2)%n],j/8)) [q[0],H*q[1]]]);
}
module inlay_band(depth,gap,outer=0){
    intersection(){difference(){translate([outer,0,0])skin();translate([-depth,0,0])skin();} pad_mask(gap);}
}

// Shared boundary between two colours; exported lid and grip are volumes
// of the same rigid part and are assigned two filaments in Bambu Studio.
module colour_zone(){inlay_band(1.38,0,2);}
module lid_light(){difference(){lid_raw();colour_zone();}}
module lid_dark(){intersection(){lid_raw();colour_zone();}}
module bought_body(){
    union(){
        box(6,3.5,-6.16,-2.64);
        roundbox(3,1.85,.45,-2.66,-1.86);
        for(x=[-3.25,3.25])translate([x,0,0])box(.8,.70,-10.16,-4.95);
    }
}
if(part=="spec")echo([H,tilt,split,wall,[for(k=names)ctrl(k)],mount_yz,guide_yz,mic_y,mic_z,board_z,board_y]);
else if(part=="main")main_body();
else if(part=="lid")lid_light();else if(part=="grip")lid_dark();
else if(part=="lid_full")lid_raw();
else if(part=="board_seat_test")main_body();
else if(part=="arm_test")for(s=[-1,1])latch_at(s)clasp_arm();
else if(part=="wires")wire_array();
else if(part=="switch")bought_body();
else if(part=="assembly"){
 color("Ivory"){main_body();lid_light();}color("#3e4247")lid_dark();
 for(k=names)at_key(k){color("#2d3033")keycap(k);color("#797b7c")bought_body();}
 if(show_board)%import("PCBA_reference.stl",convexity=12);
}
else keycap(part);
