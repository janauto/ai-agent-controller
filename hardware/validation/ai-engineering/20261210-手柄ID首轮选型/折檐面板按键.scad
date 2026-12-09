// Selected A, wired panel-switch prototype. Millimetres.
part="assembly"; // [assembly,main,lid,coupon,lid_inset,panel,finish_zone]
hole_d=7.2; // starting bore; qualify with the provided coupon first
plate_thickness=2.4;
print_pose=false;
show_board=true;
$fn=64;
H = 123;
tilt = 12;
expo = 2.65;
split = 9.7;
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
// The parting plane crosses all four shafts; lay pre-wired buttons in the saddles.
function ctrl(k)=k=="L"||k=="R"?let(y=k=="L"?-6:13.2)
    [split+.1,y,H-tan(tilt)*(y-4)-4.6,-tilt]:
    let(f=k=="V"?.667:.505) [split+.1,profile_at(f,3)-2.7,H*f,-90];
module at_key(k){a=ctrl(k);translate([a[0],a[1],a[2]])rotate([a[3],0,0])children();}
names=["L","R","V","S"];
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
// Screw-on, back-inserted switches with a flat washer seat outside.
// The undercut sets a reproducible local panel thickness around the hole.
module blank_land(){
    hull(){pin(0,0,-4.0,-3.94,18.1);pin(0,0,-.14,0,16.8);}
}
// One rounded trigger housing encloses both terminal barrels at the
// tightest point in the finger waist. The side cover splits this feature.
module trigger_housing(){
    hull(){
        for(k=["V","S"])at_key(k){
            translate([-2.0,0,0])roundbox(21.6,20.4,8.5,-12.4,-12.32);
            translate([-.9,0,0])roundbox(19.0,18.9,8.5,-5.7,-5.62);
            pin(0,0,-1.0,-.92,17.2);
            pin(0,0,-.25,-.16,15.7);
        }
    }
}
module cut_seat(){
    pin(0,0,-.001,1.0,14.2);
    translate([0,0,.98])cylinder(h=3.22,d1=14.2,d2=16.2);
    pin(0,0,4.19,28,16.2);
    pin(0,0,-plate_thickness-.04,.1,hole_d);
    pin(0,0,-22,-plate_thickness,13.1);
}
module shell(){
    difference(){
        union(){
            difference(){skin();skin(true);}
            intersection(){scale([.97,1,1])skin();supports();}
            intersection(){trigger_housing();translate([-50,6.8,0])cube([100,65,160]);}
            for(k=names){
                at_key(k)blank_land();
                intersection(){skin();at_key(k)pin(0,0,-4.85,6.5,19.1);}
            }
        }
        holes();
        for(k=names)at_key(k)cut_seat();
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
module main_body(){
    difference(){
        union(){
            intersection(){shell();slab(-45,split);}
            for(q=lid_yz)xpin(q[0],q[1],split-.1,split+.86,3.95);
        }
        for(q=lid_yz)xpin(q[0],q[1],split-6.5,split+.96,1.65);
    }
}
module solid_lid(){
    difference(){
        intersection(){shell();slab(split+.20,45);}

        for(q=lid_yz)xpin(q[0],q[1],split+.1,split+1.08,4.42);
    }
}
// The default cover is one printable piece. A 0.6 mm fine recessed edge
// locates a painted or vinyl side detail. Separate inlay is an option.
module cover(){
    difference(){
        solid_lid();
        difference(){inlay_band(.32,.30,1.0);inlay_band(.42,-.30,1.5);}
    }
}
module cover_inset(){difference(){solid_lid();inlay_band(1.38,.23,2.5);}}
module finish_zone(){difference(){inlay_band(.02,-.32,.02);holes();}}
module inlay(){difference(){inlay_band(1.15,0);holes();}}
module coupon(){
    difference(){
        hull(){for(x=[-18,18],y=[-8,8])translate([x,y,0])cylinder(h=plate_thickness,d=5);}
        for(i=[0,1,2])pin((i-1)*14,0,-.1,plate_thickness+.1,7+i*.2);
        // One corner notch indexes the 7.0 mm end.
        translate([-21,7,-.1])cube([4.3,4.3,plate_thickness+.2]);
    }
}
// Illustrative hardware, not a build part. Suppliers vary in cap and threads.
module button_metal(){
    difference(){
        union(){pin(0,0,-plate_thickness,4.8,6.8);
            pin(0,0,0,.5,10.7);
            translate([0,0,.5])cylinder(h=2.25,d=10.8,$fn=6);}
        pin(0,0,4.0,5.0,5.25);
    }
}
module button_back(){
    pin(0,0,-13.8,-plate_thickness,10.7);
    for(x=[-2.35,2.35])pin(x,0,-18.5,-13.6,2.1);
}
module button_cap(){pin(0,0,4.04,7.8,5.1);pin(0,0,7.70,9.8,6.0);}
module bought(k){at_key(k){color("Silver")button_metal();color("DarkSlateGray")button_back();color("#24282a")button_cap();}}
if(part=="spec")echo([H,tilt,split,wall,[for(k=names)ctrl(k)],mount_yz,lid_yz,mic_y,mic_z,board_z,board_y]);
else if(part=="main")main_body();
else if(part=="lid")cover();
else if(part=="finish_zone")finish_zone();
else if(part=="lid_inset")cover_inset();
else if(part=="panel"){if(print_pose)rotate([0,-90,0])inlay();else inlay();}
else if(part=="coupon")coupon();
else if(part=="button_metal")button_metal();
else if(part=="button_back")button_back();
else if(part=="button_cap")button_cap();
else{
 color("Ivory"){main_body();cover();}color("#41454a")finish_zone();for(k=names)bought(k);
 if(show_board)%import("PCBA_reference.stl",convexity=12);
}
