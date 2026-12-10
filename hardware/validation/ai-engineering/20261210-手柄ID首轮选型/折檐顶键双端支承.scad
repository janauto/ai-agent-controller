// Fold grip V4.1. Finished assembly: two printed parts. Dimensions in mm.
part="assembly"; // [assembly,main,lid_full,lid,grip,module,stem,connector,spec]
show_board=true;
board_fit=0;   // main PCB: 0 = free cover, 1.2 or 1.6 = loaded cover
latch_press=0; // validation only, inward deflection in mm
module_fit=0;  // module PCB: 0 = free spring, positive = installed thickness
module_length=16;
module_width=9;
module_thickness=1.6;
switch_height=5;       // height from daughterboard top to unloaded actuator
switch_case_height=3.5;
stem_diameter=3.6;
target_stack=6.60;     // daughterboard underside to unpressed stem tip
module_bed=.05-target_stack;      // fixed pressure-bearing spine
socket_length=17.8;    // free size before print tolerances
socket_width=10.8;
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
segments=96;
layers=84;
function ring_pt(f,i,inner)=let(
    h=inner?(wall+(H-2*wall)*f)/H:f,
    cut=inner?wall:0,
    x=profile_at(h,1)-cut, lo=profile_at(h,2)+cut, hi=profile_at(h,3)-cut,
    angle=360*i/segments, u=power(cos(angle),2/expo),
    front_expo=expo+2.65*smooth((h-.37)/.10)*(1-smooth((h-.71)/.12)),
    v=sin(angle)>0?pow(max(0,1-pow(abs(u),front_expo)),1/front_expo):power(sin(angle),2/expo),
    y=(lo+hi)/2+(hi-lo)/2*v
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
    let(f=k=="V"?.684:.520) [split+.1,profile_at(f,3)-.78,H*f,-90];
module at_key(k){a=ctrl(k);translate([a[0],a[1],a[2]])rotate([a[3],0,0])children();}

// Local Z points out through the key; local X is the direction of cover removal.
// The bought actuator sits under the printed shoe. The PCB edge stops against
// the cross-wall, and its underside sits on a narrow central load-bearing spine.
module key_socket(k){
    hull(){
        roundbox(23.2,14.1,2.0,-9.15,-8.92);
        roundbox(19.6,13.0,3.5,-4.1,-3.90);
        roundbox(13.2,12.0,5.1,-.32,-.12);
    }
}
module socket_cut(k){
    // PCB wing and body clearance. The case keys the module in both axes.
    box(socket_length,socket_width,module_bed,module_bed+2.20);
    box(6.82,6.82,module_bed+1.85,-.97);
    pin(0,0,-1.03,10,5.70);
    // Countersunk finger well. Only stock black actuator moves.
    translate([0,0,-.48])cylinder(h=1.9,d1=5.70,d2=12.2);
    pin(0,0,1.415,15,12.2);
    // Open the back below the four corner pads. Cables should be bent
    // along the underside before seating, then drawn through these exits.
    for(sign_y=[-1,1])translate([0,sign_y*3.70,0])
        box(socket_length,4.80,-15,module_bed+.04);
    // Free space above each moulded leaf, including its lead-in wedge.
    for(sign_x=[-1,1])scale([sign_x,1,1])translate([-5.55,3.63,0])
        box(9.65,2.95,module_bed+1.02,-2.40);
}
// Opposed spring tongues are printed into the two halves. One end is fixed
// outside the wing recess; the other presents a chamfer to a sliding PCB.
module module_leaf(sign_x){
    deflect=module_fit>0?max(0,module_fit-1.12):0;
    scale([sign_x,1,1])translate([0,3.68,0])hull(){
        translate([-11.28,-.68,module_bed+2.02])cube([2.48,1.36,.97]);
        translate([-2.95,-.68,module_bed+1.12+deflect])cube([.82,1.36,.97]);
    }
    scale([sign_x,1,1])translate([0,3.68,0])hull(){
        translate([-2.95,-.68,module_bed+1.12+deflect])cube([.82,1.36,.97]);
        translate([-.72,-.68,module_bed+1.99+deflect])cube([.35,1.36,.57]);
    }
}
module female_module(){
    union(){
        box(module_length,module_width,module_bed,module_bed+module_thickness);
        box(6,6,module_bed+module_thickness-.02,
            module_bed+module_thickness+switch_case_height);
        for(x=[-1,1],y=[-1,1])translate([x*(module_length/2-1.1),y*(module_width/2-1.1),0])
            pin(0,0,module_bed-1.65,module_bed+.01,1.75);
    }
}
module actuator(){
    top=module_bed+module_thickness;
    pin(0,0,top+switch_case_height-.01,top+switch_height,stem_diameter);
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
// Four wide finger pads are captive flexures of the cover. Each floats over
// the bought switch, with a travel stop on each side of the pad.
local_key="V";
cap_stroke=0;        // mm, simulated finger depression
button_gap=.50;     // radial print clearance
contact_gap=.34;    // nominal idle gap at the purchased switch stem
travel_stop=.83;    // printed stops below pad edges
function finger_width(k)= k=="V"?15.2:k=="S"?14.0:15.0;
function finger_length(k)= k=="V"?12.3:k=="S"?10.4:8.8;
function cap_base(k)=k=="V" || k=="S"?.68:.48;
function hinge_sign(k)=1;
function cap_top(k)=cap_base(k)+(k=="V"?1.26:1.14);
module finger_outline(k,delta,z0,z1){
    w=finger_width(k)+2*delta; d=finger_length(k)+2*delta;
    roundbox(w,d,min(w,d)*.46,z0,z1);
}
module key_bezel(k){
    h=(k=="V" || k=="S")?.36:.02;
    hull(){
        finger_outline(k,2.05,-3.10,-3.0);
        finger_outline(k,1.57,h-.84,h-.74);
        finger_outline(k,1.07,h-.14,h-.06);
        finger_outline(k,.72,h-.05,h);
    }
}
module clear_paddle(k){
    finger_outline(k,button_gap,-2.85,8);
    scale([1,hinge_sign(k),1]){
        translate([3.33,0,-3.13])cube([4.37,10.1,2.60]);
    }
}
module anchored_pill(k){
    translate([0,0,-cap_stroke]){
        hull(){
            finger_outline(k,-.35,cap_base(k),cap_base(k)+.12);
            finger_outline(k,0,cap_base(k)+.36,cap_base(k)+.51);
            finger_outline(k,-.42,cap_top(k)-.20,cap_top(k)-.12);
            finger_outline(k,-1.32,cap_top(k)-.04,cap_top(k));
        }
        difference(){
            finger_outline(k,-.30,-.92,cap_base(k)+.10);
            finger_outline(k,-1.24,-.95,cap_base(k)+.115);
            translate([-9.1,-2.18,-1.04])cube([7.0,4.36,1.45]);
            scale([1,hinge_sign(k),1])for(s=[-1,1])scale([s,1,1])
                translate([3.84,-3.32,-1.1])cube([6,2.33,cap_base(k)+1.21]);
        }
        if(k=="V")translate([0,-1.55,cap_top(k)-.08])hull(){
            for(x=[-1.9,1.9])translate([x,0,0])scale([1,1,.65])sphere(r=.66);
        }
        // Fixed tooling for the nominal 1.6-mm board and 5.0-mm switch.
        pin(0,0,.05+contact_gap,cap_base(k)+.24,3.35);
        scale([1,hinge_sign(k),1])
          translate([4.02,-.48,-1.62])cube([2.55,2.26,cap_base(k)+1.91]);
    }
}
function flex_z(y)= let(q=clamp((10.5-y)/9.7,0,1)) -1.77-cap_stroke*q*q*(3-q)/2;
module flex_beam(k){
    scale([1,hinge_sign(k),1])for(i=[0:7])hull(){
        for(j=[i,i+1])let(y=.8+9.7*j/8)
          translate([3.95,y-.19,flex_z(y)])cube([2.76,.38,.96]);
    }
}
module key_root(k){
    scale([1,hinge_sign(k),1])translate([3.57,9.92,-6.6])cube([3.84,2.82,7.8]);
}
module key_stops(k){
    for(sign_x=[-1,1])scale([sign_x,1,1]){
      scale([1,hinge_sign(k),1])translate([4.28,-2.90,-3.01])cube([4.56,1.45,3.01+cap_base(k)-travel_stop]);
    }
}
module pad_pieces(k){
    if(is_top(k))rocker_local(k);else {anchored_pill(k);flex_beam(k);}
}

// Both ends of each top rocker share one torsion axis across the cap width.
// The carrier stays attached to the removable cover, including its far end.
function is_top(k)=k=="L" || k=="R";
pivot_y=7.4;
pivot_z=-1.80;
top_gap=.26;
shoe_radius=2.30;
function top_angle()=asin(cap_stroke/pivot_y);
module tilt_rocker(fraction=1){
    translate([0,pivot_y,pivot_z])rotate([top_angle()*fraction,0,0])
        translate([0,-pivot_y,-pivot_z])children();
}
module top_pad(){
    hull(){
        finger_outline("L",-.26,.72,.84);
        finger_outline("L",0,.93,1.21);
        finger_outline("L",-.36,1.93,2.01);
        finger_outline("L",-1.18,2.11,2.20);
    }
    // Transverse stiffener ties the two pressure zones to the central shoe.
    roundbox(13.40,5.10,1.55,.66,1.24);
    // Cylindrical shoe with a gently crowned contact face.
    intersection(){
        translate([0,0,.05+top_gap+3])sphere(r=3,$fn=80);
        pin(0,0,.05+top_gap-.01,1.44,2*shoe_radius);
    }
    for(s=[-1,1]){
        translate([s*3.85-.72,3.60,-2.00])cube([1.44,.71,3.01]);
        hull(){
            translate([s*3.85-.72,3.63,-1.98])cube([1.44,.71,.94]);
            translate([s*2.6-.82,pivot_y-.93,pivot_z-.68])cube([1.64,1.78,1.38]);
        }
    }
    translate([-3.82,pivot_y-.93,pivot_z-.74])cube([7.64,1.86,1.48]);
}
module torsion_beams(){
    // Short coaxial beams twist about X. The rocker's stiff cross member
    // supports a thumb pressing at either end of the key.
    for(s=[-1,1])scale([s,1,1])for(i=[0:7])hull(){
        for(j=[i,i+1])let(t=j/8)
            tilt_rocker(1-t) translate([3.70+4.38*t-.07,pivot_y-.64,pivot_z-.72])
                cube([.14,1.28,1.44]);
    }
}
module rocker_local(k){
    scale([1,hinge_sign(k),1]){tilt_rocker()top_pad();torsion_beams();}
}
module yoke_local(){
    for(s=[-1,1])scale([s,1,1])translate([7.90,6.23,-4.48])cube([1.80,5.63,3.65]);
    translate([-9.70,9.21,-4.48])cube([19.40,2.65,3.65]);
    // Positive-X foot bonds the crossbar and both journals into the cover.
    translate([8.95,9.21,-5.05])cube([2.65,4.10,3.84]);
}
module yoke(k){scale([1,hinge_sign(k),1])yoke_local();}
module top_window(k){
    finger_outline(k,.70,-3.20,8.0);
    scale([1,hinge_sign(k),1]){
        translate([-10.35,5.65,-5.10])cube([20.75,6.77,4.60]);
        // Open relief above the cranked drive arms; the slot can be cleared
        // and inspected from inside the removed cover.
        translate([-5.23,2.99,-3.49])cube([10.46,4.40,3.01]);
    }
}
module top_stops(k){
    // Only the raised inboard land bears on the stiff cross member. The
    // outer edge of the cap can tilt slightly without hitting a tall stop.
    for(s=[-1,1])scale([s,1,1]){
        translate([3.91,.90,-3.12])cube([5.01,1.67,2.10]);
        translate([3.91,.94,-1.13])cube([.92,1.45,1.00]);
    }
}

module socket_frame(){
    difference(){
        union(){
           difference(){skin();skin(true);}
           intersection(){skin();chassis_bosses();}

           intersection(){skin();for(k=names)at_key(k)key_socket(k);}
           for(k=names)at_key(k)key_bezel(k);
        }
        ports();
        for(k=names)at_key(k){socket_cut(k);if(is_top(k))top_window(k);else clear_paddle(k);}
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

// Four open-front cradles. A cable pair drops in from the open face.
// The connector has a firm backing and fixed side fence; the opposite
// lengthwise leaf deflects as the housing passes its rounded entry wedge.
// [backing X, lane Y, lower connector end Z]; J5 through J8.
plug_seats=[[-5.38,-19.50,60.33],[-8.80,10.40,53.5],[-5.20,10.75,18.8],[-5.38,-18.75,15.50]];
plug_floor=-10.9;
plug_pitch=[-3,0,0,0];
module plug_rack(){
    for(i=[0:3])let(q=plug_seats[i]) translate([q[0]-plug_floor,q[1],q[2]])rotate([plug_pitch[i],0,0])translate([0,0,-30]){
        for(z=[36,51])translate([-34,-3.20,z])cube([34+plug_floor,6.4,2.25]);
        translate([plug_floor-.16,-3.47,35.8])cube([3.65,.76,17.7]);
        translate([-35,2.80,37])cube([28.2,.90,2.5]);
        translate([plug_floor+.18,2.80,38.5])cube([4.60,.9,12.6]);
        translate([0,0,48.8])linear_extrude(2.3)
            polygon([[-7.67,2.85],[-7.64,2.20],[-7.12,2.20],[-6.32,2.85]]);
    }
}
module skin_with_pockets(){
    union(){
        socket_frame();
        intersection(){skin();for(k=["L","R"])at_key(k)for(s=[-1,1])scale([s,1,1])translate([9.02,2.86,-8.20])cube([2.28,1.66,4.32]);}
        intersection(){skin();for(k=names)at_key(k){if(is_top(k))top_stops(k);else {key_stops(k);key_root(k);}}}
        for(k=names)at_key(k)intersection(){if(is_top(k))top_stops(k);else key_stops(k);finger_outline(k,-.1,-4,4);}
        intersection(){skin();for(k=names)at_key(k)for(s=[-1,1])module_leaf(s);}
    }
}
with_rack=true;
module main_geometry(){
    union(){
        intersection(){body_base();slab(-45,split);}
        if(with_rack)intersection(){skin();plug_rack();}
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
pads_on=true;
module lid_geometry(){
    difference(){
        union(){
            intersection(){body_base();slab(split+.20,45);}
            for(k=["L","R"]){at_key(k)yoke(k);intersection(){skin();at_key(k)scale([1,hinge_sign(k),1])translate([8.95,9.21,-5.05])cube([24,4.10,3.84]);}}
            if(pads_on)for(k=names)at_key(k)pad_pieces(k);
            for(s=[-1,1])latch_at(s)multmatrix([[1,0,0,0],[latch_press/19.1,1,0,-latch_press*14.5/19.1],[0,0,1,0],[0,0,0,1]])clasp_arm();
            for(i=[0:2])board_spring(mount_yz[i],i==2?-1:1);
        }
        for(q=guide_yz)xpin(q[0],q[1],split+.17,split+2.38,3.86);
    }
}
// Rounded spline silhouette of the dark side inlay, expressed in local Y/Z.
// The dark and light volumes share the same fused lid.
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
module colour_zone(){inlay_band(1.38,0,2);for(k=names)at_key(k)if(is_top(k))scale([1,hinge_sign(k),1])tilt_rocker()finger_outline(k,.18,.91,6);else translate([0,0,-cap_stroke])finger_outline(k,.18,cap_base(k)+.29,6);}
module lid_light(){difference(){lid_raw();colour_zone();}}
module lid_dark(){intersection(){lid_raw();colour_zone();}}

// Tangent flats on the heel and crown stabilize the opening-up print layout.
// The minimum solid wall at the two exterior flats is above 1.8 mm.
outer_flat=20.65;
module main_body(){intersection(){slab(-outer_flat,45);main_geometry();}}
module lid_raw(){intersection(){slab(-45,outer_flat);lid_geometry();}}
module plug_envelope(){box(2.95,5.15,0,27.5);}
// Nonprinted support blockers for the sliced crown and journals.
module exclusion(){
    for(k=["L","R"])at_key(k){
        translate([-9.6,-5.8,-3.75])cube([17.45,11.6,6.45]);
        translate([-10.2,4.0,-4.22])cube([19.0,7.15,5.5]);
    }
}
if(part=="block_main")intersection(){exclusion();slab(-45,split+1.4);}
else if(part=="block_lid")exclusion();
else if(part=="top_test") scale([1,hinge_sign(local_key),1]){tilt_rocker()top_pad();torsion_beams();yoke_local();}
else if(part=="yoke")yoke(local_key);
else if(part=="spec") echo([H,tilt,split,wall,[for(k=names)ctrl(k)],mount_yz,guide_yz,mic_y,mic_z,board_z,board_y,plug_pitch,[for(k=names)[for(v=ctrl(k))v-floor(v)]],plug_seats]);
else if(part=="main") main_body();
else if(part=="lid") lid_light();
else if(part=="grip") lid_dark();
else if(part=="lid_full") lid_raw();
else if(part=="moving") for(k=names)at_key(k)pad_pieces(k);
else if(part=="paddle_local")pad_pieces(local_key);
else if(part=="faces") for(k=names)at_key(k)anchored_pill(k);
else if(part=="module") female_module();
else if(part=="stem") actuator();
else if(part=="connector") plug_envelope();
else if(part=="assembly"){
    color("Ivory"){main_body();lid_light();}
    color("#383c3e")lid_dark();
    for(k=names)at_key(k){color("#285f77")female_module();color("#282a2b")actuator();}
    if(show_board)%import("PCBA_reference.stl",convexity=12);
}
