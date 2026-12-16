// SPDX-FileCopyrightText: 2026 Marc Chametzky
// SPDX-License-Identifier: MIT
//
// Hidden Message: a self-contained printable autostereogram customizer.
// Text mode hides a message or symbol; upload mode builds a stereogram SVG made by Stareo.
// Part of Stareo: https://github.com/Mementoria/stareo
// The Start here section is enough for most designs; open the later sections only when needed.
// Upload this file to MakerWorld's Parametric Model Maker. It needs no libraries or fonts.
// Preview shades are illustrative; print a calibration coupon with your materials.
// The stereo pairs follow Thimbleby, Inglis & Witten, "Displaying 3D Images: Algorithms
// for Single-Image Random-Dot Stereograms", IEEE Computer 27(10), 1994.

/* [1. Start here] */
// Text and symbols (text mode) hides the message below. Uploaded stereogram (upload mode) builds the panel from a Stareo SVG file and ignores every text mode setting.
Hidden_Picture = "Text and symbols"; // [Text and symbols,Uploaded stereogram]
// Text mode only: your hidden message. Short phrases work best; lowercase becomes uppercase.
Message = "HELLO";
// Text mode only: optional second line. Leave blank for a single centered line.
Second_Line = "WORLD";
// Text mode only: optional symbol on its own line.
Symbol = "None"; // [None,Heart,Star,Smile,Lightning,Sun,Moon,Music,Arrow]
// Upload mode only: the stereogram SVG file, made by Stareo. Other pictures don't work. The panel keeps the size it has in the file.
Stereogram_File = "default.svg";
// Number of filament colors, including the shading color when shading is on. For an uploaded stereogram with nine tones, 5 with shading on shows them all.
Color_Count = 2; // [2:1:9]
// Choose the colors for the pattern. Custom uses the color pickers below; Generated picks colors from Palette Seed.
Palette = "Forest"; // [Forest,Ocean,Berry,Sunset,Generated,Custom]
// Layer the last color over the other palette colors for extra shades. Five filaments can yield nine tones by default.
Use_Shading = true;
// Color of the last filament when shading is on. White is a good starting choice.
Shading_Color = "#FFFFFF"; // color

/* [2. Size and style (text mode only)] */
// Border around the panel. Plain has none.
Frame = "Rounded"; // [Plain,Square,Rounded,Double line]
// Width of the patterned area in mm; the panel adds a 4 mm margin on each side.
Field_Width = 192; // [120:1:224]
// Height of the patterned area in mm (default 105.6); the guides add a strip below.
Field_Height = 105.6; // [64:1:160]
// Background texture: single pixels (Confetti), short horizontal dashes (Horizontal flecks) or short vertical streaks (Vertical weave).
Pattern = "Confetti"; // [Confetti,Horizontal flecks,Vertical weave]
// Bottom guide shapes help the viewer bring the message into focus.
Convergence_Key = "Circles"; // [None,Circles,Diamonds,Crosses,Rings]

/* [3. Prepare to print] */
// Panel is the stereogram. Print a Calibration coupon first to check your colors. Depth proof shows the hidden shapes plainly, for checking only, and works only in text mode.
Output = "Panel"; // [Panel,Calibration,Depth proof]
// Set both the first layer height and the layer height in your slicer to this value, and turn off adaptive layer height.
Layer_Height = 0.24; // [0.12,0.16,0.2,0.24,0.28]

/* [4. Custom colors (optional)] */
// Used only when Palette is Custom. Only the first Color Count colors are used; with shading on, the last of them comes from Shading Color instead.
Color_1 = "#005640"; // color
Color_2 = "#E6AB39"; // color
Color_3 = "#D9576B"; // color
Color_4 = "#245BA0"; // color
Color_5 = "#7E4D9A"; // color
Color_6 = "#E76A27"; // color
Color_7 = "#54B7B0"; // color
Color_8 = "#222831"; // color
Color_9 = "#FFFFFF"; // color
// Changes colors only when Palette is Generated.
Palette_Seed = 23; // [1:1:9999]

/* [5. Advanced: shading] */
// Used only with shading. Opaque finish adds a tone fully covered by thick shading. Choose Translucent if the colors below still show through thick shading.
Overlay_Finish = "Opaque finish"; // [Opaque finish,Translucent]
// How many tints, or shading thicknesses, each base color gets. 1 is a good start; more need a calibration print. An uploaded stereogram uses the plain colors first, then tints for the tones it has left.
Tint_Steps = 1; // [0:1:3]
// Layers in the first tint.
Tint_First_Layers = 1; // [1:1:4]
// Additional layers for each further tint step.
Tint_Layer_Increment = 1; // [1:1:4]
// Used only with shading: layers in the fully covered shading tone, the frame and the guides. Must be more than every tint.
Reference_Patch_Layers = 4; // [2:1:16]
// Text mode only: used by the experimental Match Filter, to compare tones: how strongly one shading layer covers the color below, in percent. An estimate, not a measured filament property.
Overlay_Preview_Opacity = 38; // [1:1:100]

/* [6. Advanced: lettering, viewing and pattern (text mode only)] */
// Letter stroke width in percent. 160 is bold and tested; 100 gives thin strokes.
Stroke_Width = 160; // [100:10:180]
// Raised brings the message forward with parallel viewing; cross-eyed viewing sets it back.
Depth_Polarity = "Raised"; // [Raised,Inset]
// Larger values increase depth but can make narrow openings harder to see.
Depth_Strength = 0.3; // [0.3:0.1:1]
// Smooth gives the R a continuous diagonal leg.
R_Leg_Style = "Smooth"; // [Smooth,Pixel steps]
// Size of the guide shapes in mm.
Key_Size = 3; // [2:0.5:5]
// Pattern pixel size in mm. The default is designed for a 0.4 mm nozzle.
Pixel_Size = 0.96; // [0.8:0.04:1.6]
// Background repeat and guide spacing in mm. Leave it at 31.68 unless tuning viewing distance.
Repeat_Spacing = 31.68; // [25:0.5:38]
// Change this number for a different random pattern. The same number always gives the same pattern.
Pattern_Seed = 92323; // [1:1:999999]

/* [7. Advanced: print structure] */
// Thickness of the solid supporting foundation, in layers.
Foundation_Layers = 4; // [3:1:8]
// Color layers on top of the foundation when shading is off. With shading on, each base color after Color 1 adds one layer instead.
Mosaic_Layers = 3; // [2:1:5]
// Leave at All. Choose one color to export only that color's part, for example from desktop OpenSCAD.
Export_Part = "All"; // [All,Color 1,Color 2,Color 3,Color 4,Color 5,Color 6,Color 7,Color 8,Color 9]

/* [8. Experimental (text mode only)] */
// Leave Off. On recolors the pattern to avoid look-alike colors, but it can create blurry horizontal bands.
Match_Filter = "Off"; // [Off,On]

/* [Hidden] */
$fn = 32;
_emit_data = false;
_data_only = false;
_preview_tone_colors = [];

_upload = Hidden_Picture=="Uploaded stereogram";
// The stereogram SVG (docs/atlas-format.md) is a row of square tiles: the panel,
// the trim, then up to 16 tone levels.
_tile_pitch = 300;
_tile_window = 290;
_max_levels = 16;

// Original 5x7 alphabet and 7x7 line-art symbols, stored as queryable bitmaps.
// text() makes geometry, not a mask that the stereo functions can sample.
_alphabet = " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?.,-+:/'&()=♥★☺⚡☀☾♪→";
_glyphs = [
 ["000","000","000","000","000","000","000"],
 ["01110","10001","10001","11111","10001","10001","10001"],
 ["11110","10001","10001","11110","10001","10001","11110"],
 ["01111","10000","10000","10000","10000","10000","01111"],
 ["11110","10001","10001","10001","10001","10001","11110"],
 ["11111","10000","10000","11110","10000","10000","11111"],
 ["11111","10000","10000","11110","10000","10000","10000"],
 ["01111","10000","10000","10111","10001","10001","01110"],
 ["10001","10001","10001","11111","10001","10001","10001"],
 ["11111","00100","00100","00100","00100","00100","11111"],
 ["00111","00010","00010","00010","00010","10010","01100"],
 ["10001","10010","10100","11000","10100","10010","10001"],
 ["10000","10000","10000","10000","10000","10000","11111"],
 ["10001","11011","10101","10101","10001","10001","10001"],
 ["10001","11001","11001","10101","10011","10011","10001"],
 ["01110","10001","10001","10001","10001","10001","01110"],
 ["11110","10001","10001","11110","10000","10000","10000"],
 ["01110","10001","10001","10001","10101","10010","01101"],
 ["11110","10001","10001","11110","10100","10010","10001"],
 ["01111","10000","10000","01110","00001","00001","11110"],
 ["11111","00100","00100","00100","00100","00100","00100"],
 ["10001","10001","10001","10001","10001","10001","01110"],
 ["10001","10001","10001","10001","10001","01010","00100"],
 ["10001","10001","10001","10101","10101","10101","01010"],
 ["10001","10001","01010","00100","01010","10001","10001"],
 ["10001","10001","01010","00100","00100","00100","00100"],
 ["11111","00001","00010","00100","01000","10000","11111"],
 ["01110","10001","10011","10101","11001","10001","01110"],
 ["00100","01100","00100","00100","00100","00100","01110"],
 ["01110","10001","00001","00010","00100","01000","11111"],
 ["11110","00001","00001","01110","00001","00001","11110"],
 ["00010","00110","01010","10010","11111","00010","00010"],
 ["11111","10000","10000","11110","00001","00001","11110"],
 ["01110","10000","10000","11110","10001","10001","01110"],
 ["11111","00001","00010","00100","01000","01000","01000"],
 ["01110","10001","10001","01110","10001","10001","01110"],
 ["01110","10001","10001","01111","00001","00001","01110"],
 ["1","1","1","1","1","0","1"],
 ["01110","10001","00001","00010","00100","00000","00100"],
 ["0","0","0","0","0","0","1"],
 ["00","00","00","00","00","01","10"],
 ["00000","00000","00000","11111","00000","00000","00000"],
 ["00000","00100","00100","11111","00100","00100","00000"],
 ["0","1","0","0","0","1","0"],
 ["00001","00001","00010","00100","01000","10000","10000"],
 ["1","1","0","0","0","0","0"],
 ["01100","10010","10100","01000","10101","10010","01101"],
 ["001","010","100","100","100","010","001"],
 ["100","010","001","001","001","010","100"],
 ["00000","00000","11111","00000","11111","00000","00000"],
 ["0110110","1001001","1000001","0100010","0010100","0001000","0000000"],
 ["0001000","0001000","1111111","0100010","0010100","0100010","1000001"],
 ["0011100","0100010","1010101","1000001","1011101","0100010","0011100"],
 ["0001100","0011000","0110000","1111110","0001100","0011000","0110000"],
 ["1001001","0101010","0011100","1110111","0011100","0101010","1001001"],
 ["0011100","0110000","1100000","1100000","1100000","0110000","0011100"],
 ["0001110","0001010","0001000","0001000","0111000","1111000","0110000"],
 ["0001000","0000100","0000010","1111111","0000010","0000100","0001000"]
];
function _canonical(c) =
 ord(c)>=97 && ord(c)<=122 ? chr(ord(c)-32) :
 len(search(c,"❤♡💙💚💛💜🧡🖤🤍"))>0 ? "♥" :
 len(search(c,"⭐☆🌟"))>0 ? "★" :
 len(search(c,"🙂😊😀☻"))>0 ? "☺" :
 c=="🌞" ? "☀" : c=="🌙" ? "☾" : c=="🎵" || c=="♫" ? "♪" :
 c=="➡" ? "→" : c;
function _chars(s) = [for(c=s) if(ord(c)!=65039 && ord(c)!=65038) _canonical(c)];
function _glyph(c) = let(found=search(c,_alphabet))
 assert(len(found)>0,str("Unsupported character: ",c,". Use A-Z, 0-9, space, ! ? . , - + : / ' & ( ) = or a symbol from the Symbol list."))
 _glyphs[found[0]];
function _sum(v,i=0,total=0) = i>=len(v) ? total : _sum(v,i+1,total+v[i]);
_stroke_grow = (Stroke_Width/100-1)/2;
_line_pitch = 10+2*_stroke_grow;
function _offsets(gs,i=0,total=0,out=[]) = i>=len(gs) ? out :
 _offsets(gs,i+1,total+len(gs[i][0])+2*_stroke_grow+1,concat(out,[total]));
function _line(s) = let(gs=[for(c=_chars(s)) _glyph(c)], offsets=_offsets(gs))
 [gs,offsets,len(gs)==0 ? 0 : offsets[len(gs)-1]+len(gs[len(gs)-1][0])+2*_stroke_grow];
_symbol = Symbol=="Heart" ? "♥" : Symbol=="Star" ? "★" : Symbol=="Smile" ? "☺" :
 Symbol=="Lightning" ? "⚡" : Symbol=="Sun" ? "☀" : Symbol=="Moon" ? "☾" :
 Symbol=="Music" ? "♪" : Symbol=="Arrow" ? "→" : "";
_lines = _upload ? [] : [for(s=[Message,Second_Line,_symbol]) if(len(_chars(s))>0) _line(s)];
_cols = _upload ? 0 : floor(Field_Width/Pixel_Size);
_rows = _upload ? 0 : floor(Field_Height/Pixel_Size);
_fw = _cols*Pixel_Size;
_fh = _rows*Pixel_Size;
_margin = 4;
_footer = Convergence_Key=="None" ? 4 : 12;
_pw = _fw+2*_margin;
_ph = _fh+_footer+_margin;
_far = round(Repeat_Spacing/Pixel_Size);
_eye = 2*_far;
_repeat = _far*Pixel_Size;
_depth = (Depth_Polarity=="Inset" ? -1 : 1)*Depth_Strength;
_max_depth = max(0,_depth);
_glyph_scale = len(_lines)==0 ? 1 : min(
 (_fw-_repeat-8)/max([for(line=_lines) max(1,line[2])]),
 (_fh-12)/(_line_pitch*len(_lines)-3));
_physical_count = assert(Color_Count==floor(Color_Count) && Color_Count>=2 && Color_Count<=9,"Choose 2-9 colors.") Color_Count;
_layered = Use_Shading;
_bases = _physical_count-(_layered ? 1 : 0);
_shade_index = _layered ? _physical_count-1 : -1;
_tint_layers = [for(i=[0:2]) if(i<Tint_Steps) Tint_First_Layers+i*Tint_Layer_Increment];
// Recipe: [underlying material index, overlay layers, opaque shade reference].
// The shade reference comes right after the first solid color. Tone numbers,
// and so the text patterns, depend on this order. Text mode lists each color
// with its tints. An upload has a set number of tone levels, often fewer than
// the tones here, so upload mode lists every color before any tint: otherwise
// the last colors would go unused.
function _recipe(b,s) = [b,s==0 ? 0 : _tint_layers[s-1],false];
_recipes = !_layered ? [for(m=[0:_physical_count-1]) [m,0,false]] : concat(
 [[0,0,false]], Overlay_Finish=="Opaque finish" ? [[0,Reference_Patch_Layers,true]] : [],
 _upload ? [for(s=[0:Tint_Steps]) for(b=[0:_bases-1]) if(b>0 || s>0) _recipe(b,s)] :
 [for(b=[0:_bases-1]) for(s=[0:Tint_Steps]) if(b>0 || s>0) _recipe(b,s)]);
_tones = len(_recipes);
// One layer, rounded to a binary fraction less than a billionth of a mm away.
// Sums and multiples of it are exact, so each part ends exactly where the next
// begins. With 0.2 or 0.16 itself they can differ in the last digit, and the
// combined mesh then keeps both faces.
_layer = round(Layer_Height*pow(2,32))/pow(2,32);
_base_h = Foundation_Layers*_layer;
_color_h = _layered ? 0 : Mosaic_Layers*_layer;
// In shaded mode Color 1 comes from the foundation. Each later base adds one
// cumulative layer; the shade begins as soon as a chip's last base is complete.
_overlay_z = _base_h;
_trim_material = _layered ? _shade_index : 1;
_built_tones = _upload && Output=="Panel" ? min(_tones,_max_levels) : _tones;
_max_stack_layers = max(concat([for(t=[0:_built_tones-1]) _recipes[t][0]+_recipes[t][1]],
 [Output=="Panel" && (_upload || Frame!="Plain" || Convergence_Key!="None") ? Reference_Patch_Layers : 0]));
_top_h = _base_h+(_layered ? _max_stack_layers*_layer : _color_h);
_hue = rands(0,360,1,Palette_Seed)[0];
_base_palette = Palette=="Custom" ? [Color_1,Color_2,Color_3,Color_4,Color_5,Color_6,Color_7,Color_8,Color_9] :
 Palette=="Ocean" ? ["#124B7A","#3CA6AA","#ECAD49","#DB5B65","#623D82","#ADCDE5","#265441","#25283A","#FFFFFF"] :
 Palette=="Berry" ? ["#71244B","#D57A92","#C8A049","#315B78","#66A676","#E6C8DA","#A24E22","#282432","#FFFFFF"] :
 Palette=="Sunset" ? ["#A93432","#E89C36","#613E76","#F4EE2A","#3F8E43","#4677B8","#DD93AF","#262938","#FFFFFF"] :
 Palette=="Generated" ? concat([for(i=[0:7]) _hsv((_hue+i*137.508)%360,.65+.1*(i%2),.42+.13*(i%4))],["#FFFFFF"]) :
 ["#005640","#E6AB39","#D9576B","#245BA0","#7E4D9A","#E76A27","#54B7B0","#222831","#FFFFFF"];
_palette = [for(i=[0:_physical_count-1]) _layered && i==_shade_index ? Shading_Color : _base_palette[i]];
function _hsv(h,s,v) = let(k=[for(n=[5,3,1]) (n+h/60)%6])
 [for(t=k) v*(1-s*max(0,min(t,4-t,1)))];
function _hex(c) = search(_canonical(c),"0123456789ABCDEF")[0];
function _rgb(c) = is_string(c) ? [for(i=[1,3,5]) (16*_hex(c[i])+_hex(c[i+1]))/255] : c;
function _linear(c) = c<=.04045 ? c/12.92 : pow((c+.055)/1.055,2.4);
function _lab_f(t) = t>216/24389 ? pow(t,1/3) : (24389/27*t+16)/116;
function _lab(c) = let(v=[for(t=c) _linear(t)],
 x=_lab_f((.4124564*v[0]+.3575761*v[1]+.1804375*v[2])/.95047),
 y=_lab_f(.2126729*v[0]+.7151522*v[1]+.072175*v[2]),
 z=_lab_f((.0193339*v[0]+.119192*v[1]+.9503041*v[2])/1.08883))
 [116*y-16,500*(x-y),200*(y-z)];
// Shade estimates are illustrative, not calibrated filament transmission.
_tone_colors = len(_preview_tone_colors)>0 ? [for(c=_preview_tone_colors) _rgb(c)] :
 [for(r=_recipes) let(a=_rgb(_palette[r[0]]),
 mix=1-pow(1-Overlay_Preview_Opacity/100,r[1]))
 !_layered || r[1]==0 ? a : r[2] ? _rgb(Shading_Color) : (1-mix)*a+mix*_rgb(Shading_Color)];
_trim_mix = 1-pow(1-Overlay_Preview_Opacity/100,Reference_Patch_Layers);
_trim_color = _layered && Overlay_Finish=="Translucent" ?
 (1-_trim_mix)*_rgb(_palette[0])+_trim_mix*_rgb(Shading_Color) : _rgb(_palette[_trim_material]);
_tone_lab = [for(c=_tone_colors) _lab(c)];
// Exact collisions cost 1; similar preview colors receive a smaller penalty.
// Delta-E 45 is a design heuristic, not a claimed human fusion threshold.
_match_cost = [for(a=[0:_tones-1]) [for(b=[0:_tones-1])
 a==b ? 1 : pow(max(0,1-norm(_tone_lab[a]-_tone_lab[b])/45),2)]];

// Expand the bitmap's ink before stereo encoding. Extra advance/padding preserves
// inter-letter and inter-line gaps while fitting the thicker glyphs to the panel.
function _bitmap_hit(g,x,y) =
 x < -_stroke_grow || x >= len(g[0])+_stroke_grow ||
 y < -_stroke_grow || y >= 7+_stroke_grow ? false :
 len([for(gy=[max(0,floor(y-_stroke_grow)):min(6,floor(y+_stroke_grow))])
      for(gx=[max(0,floor(x-_stroke_grow)):min(len(g[0])-1,floor(x+_stroke_grow))])
      if(g[gy][gx]=="1") 1])>0;
_r_bitmap = _glyph("R");
_r_bowl_stem = ["11110","10001","10001","11110","10000","10000","10000"];
// Replace the three enlarged stair blocks with a constant-width diagonal band.
// The bowl, counter, stem, baseline and glyph bounds retain their original shape.
// Sampling remains binary: this does not add antialias colors or intermediate depth.
function _smooth_r_hit(x,y) = let(
 top=4-_stroke_grow, bottom=7+_stroke_grow,
 center=2.5+2*(y-top)/(bottom-top), half=.5+_stroke_grow)
 _bitmap_hit(_r_bowl_stem,x,y) ||
 (y>=top && y<bottom && x>=center-half && x<center+half);
function _glyph_hit(g,x,y) = R_Leg_Style=="Smooth" && g==_r_bitmap ?
 _smooth_r_hit(x,y) : _bitmap_hit(g,x,y);
// Query the letter bitmaps directly; the hidden shape never sets a visible color.
function _mask(x,y) = len(_lines)==0 ? false : let(
 block_h=(_line_pitch*len(_lines)-3)*_glyph_scale,
 yy=(y-(_fh-block_h)/2)/_glyph_scale,
 li=floor(yy/_line_pitch), gy=yy-li*_line_pitch-_stroke_grow)
 li<0 || li>=len(_lines) || gy < -_stroke_grow || gy>=7+_stroke_grow ? false : let(
 line=_lines[li], xx=(x-(_fw-line[2]*_glyph_scale)/2)/_glyph_scale,
 hits=[for(i=[0:len(line[0])-1])
 if(_glyph_hit(line[0][i],xx-line[1][i]-_stroke_grow,gy)) 1]) len(hits)>0;
function _depth_row(y) = [for(x=[0:_cols-1]) _mask((x+.5)*Pixel_Size,(y+.5)*Pixel_Size) ? _depth : 0];
function _separation(z) = round((1-z/3)*_eye/(2-z/3));
function _visible(row,x,z,t=1) = let(ray=z+2*(2-z/3)*t/(_eye/3))
 ray>=_max_depth ? true :
 (x-t>=0 && row[x-t]>=ray) || (x+t<_cols && row[x+t]>=ray) ? false : _visible(row,x,z,t+1);
function _pairs(row,y) = [for(x=[0:_cols-1]) let(s=_separation(row[x]),
 l=x-floor((s+(s%2)*(y%2))/2),r=l+s)
 if(l>=0 && r<_cols && _visible(row,x,row[x])) [l,r]];
function _root(parents,x) = parents[x]==x ? x : _root(parents,parents[x]);
function _join(parents,pairs,i=0) = i>=len(pairs) ? parents : let(
 a=_root(parents,pairs[i][0]),b=_root(parents,pairs[i][1]),lo=min(a,b),hi=max(a,b))
 _join(a==b ? parents : [for(x=[0:_cols-1]) x==lo ? hi : parents[x]],pairs,i+1);
function _competing_pairs(d,labels,y) = let(
 lo=min(_separation(0),_separation(_depth))-1,
 hi=max(_separation(0),_separation(_depth))+1)
 [for(x=[0:_cols-1]) for(s=[lo:hi]) let(
 l=x-floor((s+(s%2)*(y%2))/2),r=l+s)
 if(s!=_separation(d[x]) && l>=0 && r<_cols && labels[l]!=labels[r])
 // Prioritize confusing the two intended planes over intermediate disparities.
 [labels[l],labels[r],s==_separation(d[x]==0 ? _depth : 0) ? 4 : 1]];
// This experimental objective includes occluded centers and has no patch-level
// fusion check. Lowering its score does not establish better perceived depth.
function _least(scores,i=1,best=0) = i>=len(scores) ? best :
 _least(scores,i+1,scores[i]<scores[best]-1e-9 ? i : best);
function _color_pass(roots,adj,colors,reverse=false,i=0) = i>=len(roots) ? colors : let(
 index=reverse ? len(roots)-1-i : i,node=roots[index],start=colors[node],
 scores=[for(k=[0:_tones-1]) let(c=(start+k)%_tones)
 _sum([for(neighbor=adj[index]) neighbor[1]*_match_cost[c][colors[neighbor[0]]]])],
 chosen=(start+_least(scores))%_tones,
 updated=chosen==start ? colors : [for(x=[0:_cols-1]) x==node ? chosen : colors[x]])
 _color_pass(roots,adj,updated,reverse,i+1);
function _filtered_colors(d,p,labels,colors,y) = let(
 roots=[for(x=[0:_cols-1]) if(p[x]==x) x], edges=_competing_pairs(d,labels,y),
 adj=[for(node=roots) [for(edge=edges) if(edge[0]==node || edge[1]==node)
 [edge[0]==node ? edge[1] : edge[0],edge[2]]]],
 first=_color_pass(roots,adj,colors), second=_color_pass(roots,adj,first,true))
 _color_pass(roots,adj,second);
function _stereo_row(y) = let(d=_depth_row(y), p=_join([for(x=[0:_cols-1]) x],_pairs(d,y)),
 labels=[for(x=[0:_cols-1]) _root(p,x)],
 noise=rands(0,_tones,_cols,Pattern_Seed+104729*(Pattern=="Vertical weave" ? floor(y/3) : y)),
 initial=[for(x=[0:_cols-1]) min(_tones-1,floor(noise[Pattern=="Horizontal flecks" ? floor(x/2) : x]))],
 colors=Match_Filter=="On" ? _filtered_colors(d,p,labels,initial,y) : initial)
 [for(x=[0:_cols-1]) colors[labels[x]]];
// Merge horizontal pixels of the same material into a single rectangle.
function _runs(row,i=0,start=0,out=[]) = i>=len(row) ? concat(out,[[start,len(row),row[start]]]) :
 i==0 || row[i]==row[start] ? _runs(row,i+1,start,out) :
 _runs(row,i+1,i,concat(out,[[start,i,row[start]]]));
_pattern = !_upload && (Output=="Panel" || _emit_data) ? [for(y=[0:_rows-1]) _stereo_row(y)] : [];

module _outline(w,h,r=0) {
 if(r>0) translate([r,r]) offset(r=r) square([w-2*r,h-2*r]);
 else square([w,h]);
}
module _key_shape() {
 if(Convergence_Key=="Circles") circle(d=Key_Size);
 if(Convergence_Key=="Diamonds") polygon([[0,Key_Size/2],[Key_Size/2,0],[0,-Key_Size/2],[-Key_Size/2,0]]);
 if(Convergence_Key=="Crosses") union() {
   square([Key_Size,max(.8,Key_Size/3)],center=true);
   square([max(.8,Key_Size/3),Key_Size],center=true);
 }
 if(Convergence_Key=="Rings") difference() {
   circle(d=Key_Size); circle(d=max(.2,Key_Size-1.6));
 }
}
module _trim() {
 if(Convergence_Key!="None")
 for(x=[_pw/2-_repeat/2,_pw/2+_repeat/2]) translate([x,_footer/2]) _key_shape();
 if(Frame!="Plain") difference() {
   translate([1,1]) _outline(_pw-2,_ph-2,Frame=="Square" ? 0 : 2);
   translate([1.8,1.8]) _outline(_pw-3.6,_ph-3.6,Frame=="Square" ? 0 : 1.2);
 }
 if(Frame=="Double line") difference() {
   translate([2.6,2.6]) _outline(_pw-5.2,_ph-5.2,.8);
   translate([3.4,3.4]) square([_pw-6.8,_ph-6.8]);
 }
}
module _pattern_squares(tone) {
 translate([_margin,_footer]) scale([Pixel_Size,Pixel_Size]) union() {
 for(y=[0:_rows-1]) for(run=_runs(_pattern[y])) if(run[2]==tone)
 translate([run[0],_rows-1-y])
 // A narrow exposed-base seam prevents edge-only contacts and coincident faces.
 // This gap is empty space above the base, not a sub-nozzle extrusion line.
 // Exact binary coordinates before scaling also avoid near-coincident seams.
 translate([1/32,1/32]) square([run[1]-run[0]-1/16,1-1/16]);
 }
}
// Upload mode. These modules hold the only file access, and text mode never reaches them.
module _tile(k) {
 intersection() {
   translate([-_tile_pitch*k,0]) import(file=Stereogram_File);
   square([_tile_window,_tile_window]);
 }
}
// What the file has off the panel: outside the shape of the first tile, which
// every tile repeats, allowing 0.01 mm for rounding.
module _off_panel() {
 difference() {
   import(file=Stereogram_File);
   for(k=[0:_max_levels+1]) translate([_tile_pitch*k,0]) offset(delta=.01) _tile(0);
 }
}
// Covers every tile if the file is a stereogram, and nothing otherwise. Every
// stereogram has something in a tone level and nothing off its panel. No
// upload, or another kind of picture, fails at least one of these. Each offset
// reaches far past the tiles, so any shape at all decides its part.
module _stereogram_area() {
 reach=100000;
 difference() {
   offset(delta=reach) hull() for(i=[0:_max_levels-1]) _tile(2+i);
   offset(delta=reach) hull() _off_panel();
 }
}
module _stereogram_tile(k) { intersection() { _tile(k); _stereogram_area(); } }
// Stands in for the panel when there is no stereogram. It goes by the file's
// shapes, not its name, which may stay default.svg after an upload.
_sign = [for(s=["UPLOAD A","STAREO SVG"]) [for(c=s) _glyph(c)]];
_sign_cell = 1.6;
_sign_margin = 4;
function _sign_x(glyphs,i) = _sum([for(j=[0:1:i-1]) len(glyphs[j][0])+1]);
_sign_w = max([for(line=_sign) _sign_x(line,len(line))-1])*_sign_cell+2*_sign_margin;
_sign_h = 17*_sign_cell+2*_sign_margin;
module _without_stereogram() { difference() { children(); _stereogram_area(); } }
module _sign_text() {
 translate([_sign_margin,_sign_margin]) scale([_sign_cell,_sign_cell])
 for(li=[0:1]) for(i=[0:len(_sign[li])-1]) let(g=_sign[li][i])
 for(y=[0:6]) for(x=[0:len(g[0])-1]) if(g[y][x]=="1")
 // Slightly larger than a cell, so cells that meet only at a corner join up.
 translate([_sign_x(_sign[li],i)+x-1/16,(1-li)*10+6-y-1/16]) square(1+1/8);
}

// What both modes build: the panel, each tone's chips, and the trim.
module _panel_shape() {
 if(_upload) {
   _stereogram_tile(0);
   _without_stereogram() square([_sign_w,_sign_h]);
 } else _outline(_pw,_ph,Frame=="Rounded" || Frame=="Double line" ? 3 : 0);
}
module _tone_shape(tone) {
 if(_upload) for(i=[tone:_tones:_max_levels-1]) _stereogram_tile(2+i);
 else _pattern_squares(tone);
}
module _trim_shape() {
 if(_upload) {
   _stereogram_tile(1);
   _without_stereogram() _sign_text();
 } else _trim();
}
module _material_geometry(m) {
 if(m==0) linear_extrude(_base_h) _panel_shape();
 if(_layered) {
   // With the default four foundation layers, Color 2 is layer 5, Color 3 is
   // layer 6, and so on. Later colors sit on all earlier base colors at their
   // own pixel positions. Extrude each tone's own outline: a 2D union re-rounds
   // scaled coordinates in newer OpenSCAD, so chips stacked above would no
   // longer share these walls exactly.
   if(m>0 && m<_shade_index)
   for(t=[0:_tones-1]) if(_recipes[t][0]>=m)
   translate([0,0,_base_h+(m-1)*_layer]) linear_extrude(_layer) _tone_shape(t);
   if(m==_shade_index) {
     for(t=[0:_tones-1]) if(_recipes[t][1]>0)
     translate([0,0,_base_h+_recipes[t][0]*_layer])
     linear_extrude(_recipes[t][1]*_layer) _tone_shape(t);
     translate([0,0,_base_h]) linear_extrude(Reference_Patch_Layers*_layer) _trim_shape();
   }
 } else {
   for(t=[0:_tones-1]) if(_recipes[t][0]==m)
   translate([0,0,_base_h]) linear_extrude(_color_h) _tone_shape(t);
   if(m==_trim_material) translate([0,0,_base_h]) linear_extrude(_color_h) _trim_shape();
 }
}
function _selected(m) = Export_Part=="All" || Export_Part==str("Color ",m+1);
module panel() {
 for(m=[0:_physical_count-1]) if(_selected(m)) color(_palette[m]) _material_geometry(m);
}
module calibration() {
 // Up to eight swatches per row, ordered left-to-right then front-to-back.
 // Same substrate, base patches and overlay recipes as the actual panel.
 cols=min(8,_tones);
 for(m=[0:_physical_count-1]) if(_selected(m)) color(_palette[m]) {
   if(m==0) cube([cols*14+4,ceil(_tones/cols)*18,_base_h]);
   for(t=[0:_tones-1]) {
     if(_layered) {
       if(m>0 && m<_shade_index && _recipes[t][0]>=m)
       translate([4+(t%cols)*14,3+floor(t/cols)*18,_base_h+(m-1)*_layer])
       cube([10,12,_layer]);
       if(m==_shade_index && _recipes[t][1]>0)
       translate([4+(t%cols)*14,3+floor(t/cols)*18,_base_h+_recipes[t][0]*_layer])
       cube([10,12,_recipes[t][1]*_layer]);
     } else if(_recipes[t][0]==m)
       translate([4+(t%cols)*14,3+floor(t/cols)*18,_base_h]) cube([10,12,_color_h]);
   }
 }
}
module depth_proof() {
 // Deliberately reveals the mask; this is a diagnostic, not a stereogram print.
 // Whole-number cells, scaled together, share exact edges and join into one solid.
 linear_extrude(_layer) scale([Pixel_Size,Pixel_Size])
 for(y=[0:_rows-1]) for(x=[0:_cols-1]) if(_mask((x+.5)*Pixel_Size,(y+.5)*Pixel_Size))
 translate([x,_rows-y-1]) square(1);
}

assert(_upload || Hidden_Picture=="Text and symbols","Choose Text and symbols or Uploaded stereogram.");
assert(!_upload || Output!="Depth proof","Depth proof works only with text and symbols: an uploaded stereogram doesn't include its depth.");
assert(is_bool(Use_Shading),"Use Shading must be true or false.");
assert(Overlay_Finish=="Opaque finish" || Overlay_Finish=="Translucent","Choose Opaque finish or Translucent.");
assert(Tint_Steps==floor(Tint_Steps) && Tint_Steps>=0 && Tint_Steps<=3,"Choose 0-3 tint steps.");
assert(!_layered || Overlay_Finish!="Translucent" || Tint_Steps>=1,"Translucent shading needs at least one tint step.");
assert(_tones>=2,"At least two tones are required.");
assert(Export_Part=="All" || len([for(m=[0:_physical_count-1]) if(_selected(m)) m])==1,str("Export Part must be All or Color 1 to Color ",_physical_count,"."));
assert(Pixel_Size>=.8 && Pixel_Size<=1.6,"Pixel size must be 0.8-1.6 mm.");
// Check the sizes asked for, not the pattern after it is cut to whole pixels,
// so every slider value works at every pixel size.
assert(Field_Width>=120 && Field_Width<=224 && Field_Height>=64 && Field_Height<=160,"Pattern size is outside the supported range.");
assert(Repeat_Spacing>=25 && Repeat_Spacing<=38,"Repeat spacing must be 25-38 mm.");
assert(Depth_Strength>=.3 && Depth_Strength<=1,"Depth strength must be 0.3-1.");
assert(Stroke_Width>=100 && Stroke_Width<=180,"Stroke width must be 100-180 percent.");
assert(len(_tone_colors)==_tones,"The preview palette must match the tone count.");
assert(len(search(Layer_Height,[.12,.16,.2,.24,.28]))==1,"Choose a supported layer height.");
assert(Foundation_Layers==floor(Foundation_Layers) && Foundation_Layers>=3 && Foundation_Layers<=8,"Foundation needs 3-8 whole layers.");
assert(Tint_First_Layers==floor(Tint_First_Layers) && Tint_First_Layers>=1 && Tint_First_Layers<=4,"First tint needs 1-4 whole layers.");
assert(Tint_Layer_Increment==floor(Tint_Layer_Increment) && Tint_Layer_Increment>=1 && Tint_Layer_Increment<=4,"Tint increment needs 1-4 whole layers.");
assert(Reference_Patch_Layers==floor(Reference_Patch_Layers) && Reference_Patch_Layers>=2 && Reference_Patch_Layers<=16,"Reference patch needs 2-16 whole layers.");
assert(Overlay_Preview_Opacity>=1 && Overlay_Preview_Opacity<=100,"Preview opacity must be 1-100 percent.");
assert(Mosaic_Layers==floor(Mosaic_Layers) && Mosaic_Layers>=2 && Mosaic_Layers<=5,"Mosaic needs 2-5 whole layers.");
assert(!_layered || Reference_Patch_Layers>max(concat([0],_tint_layers)),"Reference patch must be thicker than every tint; increase Reference Patch Layers or reduce tint steps/thickness.");
assert(_upload || Output=="Calibration" || (len(_lines)>0 && _sum([for(line=_lines) len([for(g=line[0]) for(row=g) for(c=row) if(c=="1") 1])])>0),"Enter a message or choose a symbol.");
assert(_upload || Output=="Calibration" || _glyph_scale>=2*Pixel_Size,"Message is too long for clear stereo lettering. Shorten it, split it into two lines, enlarge the panel, or use a smaller pixel size.");

// A panel from a file with fewer tone levels than this can be lower.
_up_to = _upload && Output=="Panel" ? "up to " : "";
echo(str("PRINT: ",_physical_count," physical filaments; ",_up_to,_built_tones," tones; ",
 _layered ? (_bases==1 ? "one change to the shading color" : "base colors stacked one layer each, shading on top") : "solid colors side by side",
 "; layer height ",Layer_Height," mm; foundation ends at Z=",_base_h," mm",
 _layered ? str("; first shading layer ",Foundation_Layers+1) : str("; color band ends at Z=",_base_h+_color_h," mm"),
 "; maximum height ",_up_to,_top_h," mm",
 _upload ? "." : str("; guide separation ",_repeat," mm.")));
if(_emit_data) {
 echo(META=[_cols,_rows,Pixel_Size,_pw,_ph,_margin,_footer,_base_h,_top_h,_repeat,_layered,
 [for(r=_recipes) r[1]],_palette,_tones,_depth,_glyph_scale,Stroke_Width,
 _bases,_physical_count,Use_Shading,_shade_index,_recipes,_tone_colors,_overlay_z,_trim_material,
 [for(m=[0:_physical_count-1]) str("Color ",m+1)],_trim_color]);
 // PAIRS lists the [left, right] cells that _pairs links in each row, so the
 // tests can compare them with the Python reference's solver.
 if(!_upload) for(y=[0:_rows-1]) let(d=_depth_row(y)) {
   echo(ROW=[y,_pattern[y]]); echo(DEPTH=[y,d]); echo(PAIRS=[y,_pairs(d,y)]);
 }
}
if(!_data_only) {
 if(Output=="Panel") panel();
 if(Output=="Calibration") calibration();
 if(Output=="Depth proof") depth_proof();
}
