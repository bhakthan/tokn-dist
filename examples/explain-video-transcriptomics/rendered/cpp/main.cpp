// TOKN /explain-video studio. All receipt content enters via loadStoryboardData().
#include "engine.hpp"
#include "scene_data.hpp"

#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <map>
#include <sstream>
#include <stdexcept>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

using namespace tokn_explainer;
using std::string;
using std::to_string;

namespace {

Color tone(string_view name) {
    if (name=="pass" || name=="emerald") return mint;
    if (name=="block" || name=="fail" || name=="crimson") return red;
    if (name=="warn" || name=="amber") return amber;
    if (name=="violet") return lilac;
    return cyan;
}
string number(float x,int places=1) {
    std::ostringstream out;
    out<<std::fixed<<std::setprecision(places)<<x;
    return out.str();
}
string upper(string text) {
    for (char& c : text) c=char(std::toupper(static_cast<unsigned char>(c)));
    return text;
}
string padded(int n) { return (n<10 ? "0" : "")+to_string(n); }
int frames(const SceneSpec& sc,int fps) {
    return std::max(fps,int(std::lround(sc.duration_sec*fps)));
}

// Both encoders use the same compiled frame clock.
void timeline(const StoryboardData& sb) {
    std::cout<<"{\"width\":"<<sb.width<<",\"height\":"<<sb.height
             <<",\"fps\":"<<sb.fps<<",\"scenes\":[";
    for (const auto& sc : sb.scenes) {
        bool alert=std::any_of(sc.qc_samples.begin(),sc.qc_samples.end(),
                               [](const auto& s){ return s.phase=="QUARANTINED"; }) ||
                   std::any_of(sc.corridors.begin(),sc.corridors.end(),
                               [](const auto& c){ return c.blocked; });
        if (&sc!=&sb.scenes.front()) std::cout<<',';
        std::cout<<"{\"duration_sec\":"<<std::setprecision(9)<<sc.duration_sec
                 <<",\"frames\":"<<frames(sc,sb.fps)<<",\"alert\":"<<(alert?"true":"false")<<"}";
    }
    std::cout<<"]}\n";
}

void check(FrameBuffer& f,Vec2 p,float r,Color c) {
    Vec2 knee=p+Vec2{-r*.24f,r*.6f};
    f.line(p+Vec2{-r,-r*.1f},knee,c,r*.27f);
    f.line(knee,p+Vec2{r,-r*.7f},c,r*.27f);
}
void shield(FrameBuffer& f,Vec2 p,float r,Color c) {
    const std::array<Vec2,8> shape{{{0,-1},{.82f,-.66f},{.72f,.27f},{.43f,.71f},
                                     {0,1},{-.43f,.71f},{-.72f,.27f},{-.82f,-.66f}}};
    for (size_t i=0; i<shape.size(); ++i)
        f.line(p+shape[i]*r,p+shape[(i+1)%shape.size()]*r,c,1.6f);
    f.line(p+Vec2{0,-r*.49f},p+Vec2{0,r*.05f},c,1.7f);
    f.circle(p+Vec2{0,r*.44f},1.1f,c);
}
void pill(FrameBuffer& f,Vec2 p,float w,float h,string_view text,Color c,float size) {
    f.fillRoundRect(p.x-w*.5f,p.y-h*.5f,w,h,h*.5f,c.fade(.11f));
    f.strokeRoundRect(p.x-w*.5f,p.y-h*.5f,w,h,h*.5f,c.fade(.57f));
    size=fitText(text,size,w-18);
    f.center(p.x,p.y-size*.5f,text,c,size,.131f);
}

struct Focus {
    string_view label;
    float alpha, pulse, progress;
    explicit operator bool() const { return alpha>0; }
};

// Resolve the cue where the target is laid out, using scene-local seconds.
Focus focus(const SceneSpec& sc,float t,string_view target,string_view style) {
    for (const auto& cue : sc.focus_cues) {
        if (cue.target_id!=target || cue.style!=style) continue;
        float start=cue.start_frac*sc.duration_sec, end=cue.end_frac*sc.duration_sec;
        if (t<start || t>end || end<=start) continue;
        float fade=std::min(.24f,(end-start)*.25f);
        return {cue.label,ease(std::min(t-start,end-t)/fade),
                .5f-.5f*std::cos((t-start)*tau*.8f),(t-start)/(end-start)};
    }
    return {};
}

void focusPill(FrameBuffer& f,Focus cue,Vec2 p,Vec2 pin,Color c) {
    float half=std::min(155.f,measureText(cue.label,12.3f)*.5f+19);
    float side=pin.x>p.x ? 1.f : -1.f;
    Vec2 edge=std::abs(pin.x-p.x)>half
        ? Vec2{p.x+side*half,p.y}
        : Vec2{pin.x,p.y+(pin.y>p.y ? 16.f : -16.f)};
    // Keep longer leaders distinct from the moving data paths.
    if ((pin-edge).length()>35) f.dashed(edge,pin,c.fade(cue.alpha),1.6f,4,4);
    else f.line(edge,pin,c.fade(.9f*cue.alpha),1.5f);
    f.addGlow(pin,13,c.fade(.45f*cue.alpha));
    f.circle(pin,2.8f,c.fade(cue.alpha));
    f.fillRoundRect(p.x-half,p.y-16,2*half,32,16,navy.fade(cue.alpha));
    f.fillRoundRect(p.x-half,p.y-16,2*half,32,16,c.fade(.16f*cue.alpha));
    f.strokeRoundRect(p.x-half,p.y-16,2*half,32,16,c.fade(cue.alpha),1.45f);
    float size=fitText(cue.label,12.3f,2*half-26);
    f.center(p.x,p.y-size*.55f,cue.label,white.fade(cue.alpha),size,.13f);
}

void focusRing(FrameBuffer& f,Focus cue,Vec2 p,float radius,Vec2 label) {
    if (!cue) return;
    float r=radius+3.5f*cue.pulse;
    f.ring(p,r,amber.fade(.12f*cue.alpha),11);
    f.ring(p,r,amber.fade(.26f*cue.alpha),6);
    f.ring(p,r,amber.fade(cue.alpha),2);
    for (int i=0; i<4; ++i)
        f.arc(p,r,pi*(.25f+i*.5f)-.14f,.28f,white.fade(cue.alpha),3);
    Vec2 direction=label-p;
    focusPill(f,cue,label,p+direction*(r/direction.length()),amber);
}

void focusShield(FrameBuffer& f,Focus cue,Vec2 p,float idle,float radius,Vec2 label) {
    float r=idle+(radius+2*cue.pulse-idle)*cue.alpha;
    if (cue) {
        f.addGlow(p,2.1f*r,red.fade((.47f+.25f*cue.pulse)*cue.alpha));
        f.circle(p,r+1,Color{92,13,41}.fade(cue.alpha));
        Vec2 direction=label-p;
        focusPill(f,cue,label,p+direction*(r/direction.length()),red);
    }
    shield(f,p,r,mix(red,white,cue.alpha*.46f));
}

void telemetry(FrameBuffer& f,Vec2 p,float r,float t,Color c) {
    f.ring(p,r,c.fade(.18f));
    for (int k=0; k<96; ++k) {
        float a=tau*k/96+t*.075f;
        f.line(p+polar(r-3,a),p+polar(r-(k%8 ? 6:13),a),c.fade(k%8?.22f:.68f));
    }
    for (int i=0; i<3; ++i) {
        float a=i*tau/3+t*.36f;
        f.arc(p,r+5,a,.65f,c.fade(.66f),1.6f);
        Vec2 dot=p+polar(r+5,a+.65f);
        f.addGlow(dot,18,c.fade(.6f));
        f.circle(dot,2.6f,white);
    }
}
void paragraph(FrameBuffer& f,float x,float y,float width,float height,
               string_view text,Color c,float size,size_t maxLines=0) {
    // Reserve space below every baseline, including the final descender.
    for (; size>=9; size-=.25f) {
        float step=size*1.58f;
        auto lines=wrapText(text,size,width);
        if ((!maxLines || lines.size()<=maxLines) && lines.size()*step<=height) {
            if (lines.size()>1 && measureText(lines.back(),size)<width*.5f) {
                for (float target : {.76f,.84f,.92f}) {
                    if (wrapText(text,size,width*target).size()==lines.size()) {
                        width*=target;
                        break;
                    }
                }
            }
            float top=y+(height-lines.size()*step)*.5f+size*.14f;
            f.drawWrappedText(x,top,width,text,c,size,step);
            return;
        }
    }
    throw std::runtime_error("Text exceeds its allocated panel; refusing to truncate");
}

void header(FrameBuffer& f,const StoryboardData& sb,const SceneSpec& sc,float lift) {
    for (int i=0; i<3; ++i) {
        float x=38+i*10.f;
        f.line({x,42},{x+9,22},i==2 ? mint : cyan,5.2f);
    }
    f.drawText(80,24,"TOKN",white,16,.19f,1.3f);
    f.line({163,21},{163,43},soft.fade(.35f));
    f.drawText(184,27,upper(sb.domain),cyan,10.5f,.12f,1.7f);
    f.drawText(605,26,"SCENE "+to_string(sc.index+1)+"/"+to_string(sb.scenes.size()),soft,11,.12f,1);
    f.line({742,22},{742,42},soft.fade(.3f));
    f.ring({783,32},9,mint,1.4f);
    check(f,{783,32},4.6f,mint);
    f.drawText(806,26,sb.mode_label,mint,11,.13f,.75f);
    pill(f,{1134,32},226,32,sc.badge,tone(sc.badge_tone),11.5f);
    f.line({33,59.5f},{1247,59.5f},soft.fade(.19f));
    f.line({33,59.5f},{143,59.5f},cyan,1.7f);
    float title=fitText(sc.title,28,1205);
    f.drawText(36,76+lift,sc.title,white,title,.134f);
    f.drawText(36,119+lift*.6f,sc.subtitle,soft,fitText(sc.subtitle,13.1f,1200));
}

void callouts(FrameBuffer& f,const SceneSpec& sc,float offset) {
    Color accent=tone(sc.badge_tone);
    float x=862.5f+offset;
    f.glass(x,151.5f,385,390,accent);
    f.addGlow({x+30,181},53,accent.fade(.083f));
    f.strokeRoundRect(x+22,172,17,21,3,accent,1.5f);
    for (int j=0; j<3; ++j) f.line({x+26,178+j*4.f},{x+35-j*1.5f,178+j*4.f},accent,1.3f);
    f.drawText(x+55,176,"RECEIPT CALLOUTS",white,12.6f,.143f,1);
    f.line({x+21,211.5f},{x+363,211.5f},soft.fade(.22f));
    if (sc.callouts.empty()) return;
    float slot=318.f/sc.callouts.size();
    for (size_t i=0; i<sc.callouts.size(); ++i) {
        float y=212+i*slot;
        if (i) f.line({x+48,y-.5f},{x+363,y-.5f},soft.fade(.135f));
        Vec2 p{x+27,y+slot*.5f};
        f.addGlow(p,16,accent.fade(.26f));
        f.ring(p,6,accent.fade(.45f));
        f.circle(p,2.75f,accent);
        paragraph(f,x+49,y+4,315,slot-8,sc.callouts[i],{222,235,248},13.4f);
    }
}

void footer(FrameBuffer& f,const StoryboardData& sb,const SceneSpec& sc,int frame,int total) {
    f.glass(32.5f,558.5f,1215,125,cyan);
    f.line({1062.5f,574},{1062.5f,668},soft.fade(.24f));
    f.line({53,623.5f},{1040,623.5f},soft.fade(.17f));
    f.fillRoundRect(51,577,3,26,1.5f,cyan);
    f.fillRoundRect(51,639,3,26,1.5f,amber);
    paragraph(f,67,564,971,56,sc.narration,white,14.7f,3);
    paragraph(f,67,627,971,51,sb.disclaimer,{255,220,165},12.5f);
    int tenths=frame*10/sb.fps;
    string clock=padded(tenths/600)+":"+padded(tenths/10%60)+"."+to_string(tenths%10);
    f.center(1155,578,clock,white,18,.123f);
    f.center(1155,617,"SHA-256",mint,10,.133f,1);
    f.center(1155,643,sb.receipt_sha256.substr(0,12),soft,11.6f);
    float x=35+1210.f*frame/std::max(1,total-1);
    f.line({35,702},{1245,702},{37,60,83},4);
    f.line({35,702},{x,702},cyan,4);
    int start=0;
    for (const auto& scene : sb.scenes) {
        if (start) {
            float tick=35+1210.f*start/(total-1);
            f.line({tick,696},{tick,708},white.fade(.75f),1.4f);
        }
        start+=frames(scene,sb.fps);
    }
    f.addGlow({x,702},15,cyan.fade(.6f));
    f.circle({x,702},4,white);
}

void hero(FrameBuffer& f,const StoryboardData& sb,const SceneSpec& sc,float t,float intro) {
    Vec2 center{437,347};
    f.addGlow(center,322,{29,136,211,85});
    telemetry(f,center,161,t,cyan);
    f.arc(center,131,-t*.44f,pi,lilac.fade(.48f));
    f.arc(center,131,pi-t*.44f,pi*.66f,cyan.fade(.64f));
    Camera camera{center,1250};
    struct Bead { Vec3 point; Color color; };
    std::vector<Bead> beads;
    auto helix=[&](float u,int strand) {
        float phase=2.15f*tau*u+.92f*t+strand*pi;
        return Vec3{(u-.5f)*710*(.82f+.18f*intro),71,0}.rotateX(phase).rotateZ(-.205f);
    };
    constexpr int steps=38;
    for (int i=0; i<=steps; ++i) {
        float u=float(i)/steps;
        for (int j=0; j<2; ++j) {
            Vec3 p=helix(u,j);
            Color c=j ? lilac : cyan;
            Color depth=mix({31,66,105},c,.65f+p.z/210);
            Vec2 a=camera.project(p);
            Vec2 b=camera.project(helix(u,1-j));
            f.line(a,a+(b-a)*.48f,depth.fade(.34f),5);
            f.line(a,a+(b-a)*.48f,depth,1.7f);
            if (i) {
                Vec2 prev=camera.project(helix(u-1.f/steps,j));
                f.line(prev,a,depth.fade(.25f),9);
                f.line(prev,a,depth,3.8f);
                f.line(prev,a,white.fade(.43f),1);
            }
            beads.push_back({p,depth});
        }
    }
    std::sort(beads.begin(),beads.end(),[](auto a,auto b) { return a.point.z<b.point.z; });
    for (const auto& bead : beads) {
        auto p=camera.project(bead.point);
        float radius=6.25f+.035f*bead.point.z;
        f.addGlow(p,radius*4,bead.color.fade(.38f));
        f.sphere(p,radius,bead.color);
    }
    f.addGlow(center,155,cyan.fade(.42f));
    f.circle(center,86,{7,22,44});
    f.addGlow(center+Vec2{0,-30},93,cyan.fade(.14f));
    f.ring(center,85,cyan,1.75f);
    f.ring(center,79,soft.fade(.38f));
    f.arc(center,92,t*.73f,2.25f,mint,3);
    f.arc(center,92,t*.73f+pi,2.25f,lilac,3);
    f.center(center.x,center.y-22,"TOKN",white,27,.173f,1.45f);
    f.center(center.x,center.y+21,sb.domain,cyan,10.2f);
    focusRing(f,focus(sc,t,"hub_seal","ring"),center,102,{center.x,206});
}

void qc(FrameBuffer& f,const SceneSpec& sc,float t) {
    f.glass(32.5f,151.5f,810,390);
    auto samples=sc.qc_samples;
    std::stable_partition(samples.begin(),samples.end(),[](const auto& s){ return s.verdict!="PASS"; });
    f.drawText(56,165,"SAMPLE",soft,10.8f,.12f,.7f);
    f.center(465,165,"RIN",soft,10.8f);
    f.center(541,165,"MAP",soft,10.8f);
    f.center(633,165,"rRNA",soft,10.8f);
    f.center(748,165,"STATUS",soft,10.8f);
    f.line({49,183.5f},{826,183.5f},soft.fade(.2f));
    constexpr float track=199, span=221, scale=10;
    float pulse=.5f+.5f*std::sin(t*4);
    for (size_t i=0; i<samples.size(); ++i) {
        const auto& s=samples[i];
        float y=253+42.5f*i;
        bool pass=s.verdict=="PASS", quarantine=s.phase=="QUARANTINED";
        auto cue=focus(sc,t,"sample:"+s.sample,"shield");
        Color c=pass ? mint : (s.verdict=="WARN" ? amber : red);
        if (!pass) {
            f.fillRoundRect(44,y-21,787,42,9,c.fade(.1f));
            f.strokeRoundRect(44,y-21,787,42,9,c.fade(.65f+.35f*pulse+cue.alpha),1.5f+cue.alpha);
            f.addGlow({73,y},49,c.fade(.08f+.1f*pulse));
        } else if (i>1) f.line({56,y-21.25f},{817,y-21.25f},soft.fade(.1f));
        f.drawText(56,y-6.3f,s.sample,white,fitText(s.sample,13,128));
        float u=std::max(0.f,t-.074f*i);
        float spring=1-std::exp(-7.7f*u)*(std::cos(9*u)+.85556f*std::sin(9*u));
        float w=span*unit(spring*s.rin/scale);
        f.fillRoundRect(track,y-5,span,10,5,{37,58,80});
        f.fillRoundRect(track,y-5,w,10,5,c.fade(.82f));
        if (w>6) {
            f.line({track+4,y-2.5f},{track+w-4,y-2.5f},white.fade(.35f));
            f.addGlow({track+w-4,y},14,c.fade(.39f));
            f.circle({track+w-5,y},2.3f,white);
        }
        f.center(465,y-6.5f,number(s.rin),c,13,.142f);
        f.center(541,y-6.5f,number(s.map_rate)+"%",white,13);
        f.center(633,y-6.5f,number(s.rrna_rate)+"%",white,13);
        if (quarantine || cue) focusShield(f,cue,{682,y},9,15,{677,206});
        pill(f,{quarantine ? 762.f : 748.f,y},quarantine ? 121:87,25,
             quarantine ? s.phase : s.verdict,c,10.8f);
    }
    // This storyboard has verdicts, not a RIN gate. A director's reference
    // can annotate the axis, but must never be used to classify any sample.
    if (const char* reference=std::getenv("TOKN_RIN_GUIDE")) {
        float guide=std::stof(reference);
        if (!(guide>=0 && guide<=scale)) throw std::runtime_error("RIN guide outside axis");
        float x=track+span*guide/scale;
        f.center(310,165,"RIN = "+number(guide)+" (visual guide)",amber,10.5f);
        f.line({x,184},{x,523},amber.fade(.09f),10);
        f.line({x,184},{x,523},amber.fade(.18f),5);
        f.line({x,184},{x,523},amber,1.65f);
        f.addGlow({x,184+339*cycle(t*.42f)},20,amber.fade(.38f));
    } else {
        f.center(310,165,"RIN / "+number(0,0)+" - "+number(scale,0),soft,10.8f);
    }
}

void packet(FrameBuffer& f,const Bezier& path,float u,Color col,float size) {
    Vec2 p=path.at(u);
    for (int k=1; k<=9; ++k) {
        float pos=std::max(0.f,u-.007f*k);
        f.line(path.at(pos),path.at(std::min(u,pos+.007f)),col.fade(1-k*.09f),size*.88f);
    }
    f.addGlow(p,size*6,col.fade(.45f));
    f.circle(p,size,col);
    f.circle(p,size*.6f,white);
}
void ribbon(FrameBuffer& f,const Bezier& path,float t,Color a,Color b,int count) {
    f.curve(path,a.fade(.065f),b.fade(.065f),14);
    f.curve(path,a.fade(.18f),b.fade(.18f),6);
    f.curve(path,a.fade(.82f),b.fade(.82f),2);
    for (int i=0; i<count; ++i) {
        float u=cycle(t+float(i)/count);
        packet(f,path,u,mix(a,b,u),i==0 ? 4.1f : 2.8f);
    }
}
void node(FrameBuffer& f,Vec2 p,float w,float h,string_view label,Color c,float size) {
    f.addGlow(p,w*.74f,c.fade(.1f));
    f.fillRoundRect(p.x-w*.5f,p.y-h*.5f,w,h,h*.5f,navy);
    f.fillRoundRect(p.x-w*.5f,p.y-h*.5f,w,h,h*.5f,c.fade(.12f));
    f.strokeRoundRect(p.x-w*.5f,p.y-h*.5f,w,h,h*.5f,c.fade(.84f),1.4f);
    f.center(p.x,p.y-size*.5f,label,white,fitText(label,size,w-25),.128f);
    for (int side : {-1,1}) {
        Vec2 port=p+Vec2{w*.5f*side,0};
        f.addGlow(port,17,c.fade(.42f));
        f.circle(port,3,c);
    }
}
void topology(FrameBuffer& f,const SceneSpec& sc,float t) {
    Color c=sc.batch_connected ? mint : red;
    f.glass(32.5f,151.5f,810,390,c);
    f.center(154,188,"BATCHES",cyan,11,.134f,1.25f);
    f.center(719,188,"CONDITIONS",c,11,.134f,1.25f);
    f.addGlow({436,338},193,c.fade(.08f));
    f.ring({436,338},92,cyan.fade(.12f));
    f.ring({436,338},105,cyan.fade(.1f));
    std::map<string,float> batches,conditions;
    for (size_t i=0;i<sc.batches.size();++i) batches[sc.batches[i]]=265+146*i;
    for (size_t i=0;i<sc.conditions.size();++i) conditions[sc.conditions[i]]=265+146*i;
    Vec2 pin{436,338};
    for (size_t i=0; i<sc.batch_edges.size(); ++i) {
        const auto& e=sc.batch_edges[i];
        float a=batches.at(e.batch), b=conditions.at(e.condition);
        float bow=a==b ? (a<338 ? -49 : 49) : 0;
        Bezier path{{239,a},{396,a+bow},{477,b+bow},{634,b}};
        if (path.at(.5f).y<pin.y) pin=path.at(.5f);
        ribbon(f,path,t*.345f+i*.163f,a<338?cyan:lilac,c,4);
    }
    for (auto& [label,y] : batches) node(f,{154,y},170,57,label,cyan,17);
    for (auto& [label,y] : conditions) node(f,{719,y},170,57,label,c,17);
    pill(f,{437,495},633,41,sc.batch_status_label,c,12.5f);
    if (auto cue=focus(sc,t,"bipartite_graph","callout")) {
        focusPill(f,cue,{pin.x,187+4*cue.pulse},pin,cyan);
        f.ring(pin,6+3*cue.pulse,cyan.fade(cue.alpha),1.5f);
    }
}

void volcano(FrameBuffer& f,const SceneSpec& sc,float t) {
    f.glass(32.5f,151.5f,810,390);
    constexpr float left=108,top=213,right=812,bottom=476;
    float xExtent=sc.de_lfc, yCut=-std::log10(sc.de_alpha), yExtent=yCut;
    for (auto& pt : sc.volcano_points) {
        xExtent=std::max(xExtent,std::abs(pt.log2_fc));
        yExtent=std::max(yExtent,pt.neg_log10_padj);
    }
    xExtent=std::ceil(xExtent+1);
    yExtent=std::ceil(yExtent+.5f);
    auto X=[&](float x) { return left+(right-left)*.5f*(1+x/xExtent); };
    auto Y=[&](float y) { return bottom-(bottom-top)*y/yExtent; };
    Color ns{139,161,193};
    auto legend=[&](float x,string_view name,Color c) {
        f.circle({x,181},4.5f,c);
        f.drawText(x+12,175.5f,name,soft,10.6f);
    };
    legend(59,"Up",red);
    legend(120,"Down",cyan);
    legend(206,"Not significant",ns);
    f.dashed({378,181},{406,181},amber,1.6f);
    f.drawText(415,175.5f,upper(sc.de_method)+"-FDR "+sc.de_adj_col+" <= "+number(sc.de_alpha,2),amber,10.6f);
    f.dashed({638,181},{666,181},cyan,1.6f);
    f.drawText(675,175.5f,"|log2FC| >= "+number(sc.de_lfc),cyan,10.6f);
    float cutoff=Y(yCut);
    f.fillRoundRect(left,top,X(-sc.de_lfc)-left,cutoff-top,0,cyan.fade(.042f));
    f.fillRoundRect(X(sc.de_lfc),top,right-X(sc.de_lfc),cutoff-top,0,red.fade(.043f));
    for (int i=-int(xExtent); i<=xExtent; ++i) {
        float x=X(float(i));
        f.line({x,top},{x,bottom},soft.fade(i==0 ? .26f:.105f));
        f.line({x,bottom},{x,bottom+5},soft);
        f.center(x,bottom+11,to_string(i),soft,10.6f);
    }
    for (int i=0; i<=int(yExtent); ++i) {
        float y=Y(float(i));
        f.line({left,y},{right,y},soft.fade(.105f));
        f.line({left-5,y},{left,y},soft);
        f.center(left-18,y-5,to_string(i),soft,10.6f);
    }
    f.line({left,top},{left,bottom},soft,1.35f);
    f.line({left,bottom},{right,bottom},soft,1.35f);
    f.center((left+right)*.5f,514,"log2 fold change",white,12.2f);
    string axis="-log10("+sc.de_adj_col+")";
    f.drawText(55,(top+bottom+measureText(axis,12.2f))*.5f,axis,white,12.2f,.117f,0,true);
    float sweep=ease(t/.94f);
    f.dashed({left,cutoff},{left+(right-left)*sweep,cutoff},amber,1.6f,7,6);
    for (int sign : {-1,1}) {
        float x=X(sign*sc.de_lfc);
        f.dashed({x,bottom},{x,bottom-(bottom-top)*sweep},cyan.fade(.84f),1.6f);
    }
    if (auto cue=focus(sc,t,"fdr_threshold","laser")) {
        Vec2 a{left,cutoff}, b{right,cutoff};
        f.line(a,b,amber.fade(.15f*cue.alpha),12);
        f.line(a,b,amber.fade(.3f*cue.alpha),5);
        f.line(a,b,amber.fade(cue.alpha),2);
        float x=left+5+(right-left-10)*cue.progress;
        f.addGlow({x,cutoff},30,amber.fade(.85f*cue.alpha));
        f.circle({x,cutoff},4,white.fade(cue.alpha));
        focusPill(f,cue,{240,cutoff-36},{240,cutoff},amber);
    }
    // Keep each label column beyond the outermost marker's pulsing halo.
    for (int lane : {-1,1}) {
        std::vector<const VolcanoPoint*> labels;
        float extent=0;
        for (const auto& p : sc.volcano_points) {
            if (p.sig!=lane) continue;
            labels.push_back(&p);
            extent=std::max(extent,std::abs(p.log2_fc));
        }
        float lead=X(lane*extent)+lane*24;
        std::sort(labels.begin(),labels.end(),[](auto a,auto b){return a->neg_log10_padj>b->neg_log10_padj;});
        float last=top-12;
        Color c=lane>0 ? red : cyan;
        for (auto p : labels) {
            float x=X(p->log2_fc),y=Y(p->neg_log10_padj);
            float labelY=std::max(last+21,y);
            float tx=lane>0 ? lead+6 : lead-6-measureText(p->gene,12);
            float reveal=ease((t-.6f)/.55f);
            f.line({x+lane*8,y},{lead,labelY},c.fade(.86f*reveal),1.25f);
            f.drawText(tx,labelY-6,p->gene,white.fade(reveal),12,.132f);
            last=labelY;
        }
    }
    for (auto& pt : sc.volcano_points) {
        Vec2 p{X(pt.log2_fc),Y(pt.neg_log10_padj)};
        Color c=pt.sig>0 ? red : (pt.sig<0 ? cyan : ns);
        float k=ease((t-.1f-.045f*pt.neg_log10_padj)/.35f);
        if (pt.sig) {
            f.addGlow(p,24,c.fade(k*(.36f+.08f*std::sin(t*3+pt.log2_fc))));
            f.ring(p,9,c.fade(.5f*k));
        }
        f.circle(p,pt.sig ? 6.2f : 4.3f,navy);
        f.circle(p,pt.sig ? 5.6f : 3.7f,c.fade(k));
        focusRing(f,focus(sc,t,"gene:"+pt.gene,"ring"),p,14,{p.x-158,p.y});
    }
}

void blocked(FrameBuffer& f,const Bezier& path,float t,Focus cue) {
    float phase=cycle(t*.68f), hit=std::exp(-std::abs(phase-.68f)*17);
    f.curve(path,red.fade(.11f),red.fade(.19f),10);
    f.curve(path,red.fade(.55f),red,2);
    Vec2 p=path.d;
    float u=phase<.68f ? phase/.68f : 1-(phase-.68f)*1.4f;
    Vec2 packetPos=path.at(u);
    if (phase>.68f) packetPos.y-=34*(phase-.68f);
    f.addGlow(packetPos,23,red.fade(.68f));
    f.circle(packetPos,5.5f,red);
    f.circle(packetPos,2.75f,white);
    f.addGlow(p,47,red.fade(.28f+.5f*hit));
    for (int i=0; i<3; ++i)
        f.arc(p+Vec2{18,0},28+i*5+hit*2,pi-.69f,1.38f,red.fade(.84f-.28f*i),1.8f);
    f.circle(p,12,{56,18,41});
    focusShield(f,cue,p,10.8f,17,{365,502});
}

void mesh(FrameBuffer& f,const StoryboardData& sb,const SceneSpec& sc,float t) {
    f.glass(32.5f,151.5f,810,390);
    f.center(137,179,"INBOUND",cyan,10.5f,.13f,1.15f);
    f.center(392,179,"DOMAIN HUB",lilac,10.5f,.13f,1.15f);
    f.center(715,179,"OUTBOUND",mint,10.5f,.13f,1.15f);
    Vec2 hub{392,360};
    f.addGlow(hub,164,lilac.fade(.17f));
    telemetry(f,hub,100,t,lilac);
    int in=0,out=0;
    for (const auto& e : sc.corridors) {
        bool inbound=e.target==sb.domain;
        float y=inbound ? 286+148*in++ : 225+54*out++;
        float dock=hub.y+(y-hub.y)*.21f;
        Vec2 source=inbound ? Vec2{210,y} : Vec2{484,dock};
        Vec2 target=inbound ? Vec2{300,dock} : Vec2{e.blocked ? 585.f : 609.f,y};
        float dx=(target.x-source.x)*.47f;
        Bezier path{source,source+Vec2{dx,0},target-Vec2{dx,0},target};
        if (e.blocked) blocked(f,path,t,focus(sc,t,"corridor:"+e.source+":"+e.target,"shield"));
        else ribbon(f,path,t*.66f+y*.013f,inbound ? cyan : lilac,inbound ? lilac : mint,2);
        if (inbound) {
            node(f,{137,y},146,42,e.source,cyan,13.5f);
        } else {
            Color c=e.blocked ? red : mint;
            f.fillRoundRect(609,y-20,213,40,12,navy);
            f.fillRoundRect(609,y-20,213,40,12,c.fade(e.blocked ? .15f:.06f));
            f.strokeRoundRect(609,y-20,213,40,12,c.fade(e.blocked ? .94f:.43f),1.2f);
            f.drawText(622,y-6.1f,e.target,white,fitText(e.target,12.2f,86));
            pill(f,{764,y},99,23,e.blocked ? "HARD-BLOCK" : "ALLOW",c,9.2f);
        }
    }
    f.fillRoundRect(294,324,196,72,19,{20,25,61});
    f.strokeRoundRect(294,324,196,72,19,lilac,1.6f);
    f.addGlow(hub,83,lilac.fade(.12f));
    f.center(392,352,sb.domain,white,fitText(sb.domain,15.3f,170),.133f);
}

void scorecard(FrameBuffer& f,const StoryboardData& sb,const SceneSpec& sc,float t) {
    string cap;
    for (size_t i=0; i<sc.scores.size(); ++i) {
        const auto& score=sc.scores[i];
        size_t pos=score.value.find("(cap ");
        if (pos!=string::npos) cap=score.value.substr(pos+5,score.value.find(')',pos)-pos-5);
        float show=ease((t-i*.105f)/.48f);
        float x=32.5f+16*(1-show),y=151.5f+80*i;
        Color c=tone(score.tone);
        f.glass(x,y,482,70,c,14);
        f.addGlow({x+8,y+35},44,c.fade(.15f*show));
        f.fillRoundRect(x+5,y+13,4,44,2,c.fade(show));
        f.drawText(x+27,y+13,score.label,soft.fade(show),11.8f);
        f.drawText(x+27,y+38,score.value,c.fade(show),fitText(score.value,16,430),.13f);
    }
    if (cap.empty()) throw std::runtime_error("No declared confidence cap in scorecard");
    f.glass(532.5f,151.5f,310,390,mint);
    Vec2 p{687.5f,280};
    float sweep=tau*std::stof(cap)*ease((t-.15f)/1.4f);
    f.addGlow(p,145,mint.fade(.13f));
    telemetry(f,p,105,t,cyan);
    f.ring(p,82,{34,66,82},8);
    f.arc(p,82,-pi*.5f,sweep,mint,8);
    Vec2 tip=p+polar(82,-pi*.5f+sweep);
    f.addGlow(tip,28,mint.fade(.62f));
    f.circle(tip,4,white);
    f.center(p.x,p.y-30,cap,white,27,.145f);
    f.center(p.x,p.y+20,"DECLARED CAP",mint,10.4f,.13f,.55f);
    focusRing(f,focus(sc,t,"confidence_gauge","ring"),p,116,{p.x,422});
    f.ring({590,459},12,mint,1.5f);
    check(f,{590,459},6.5f,mint);
    f.drawText(615,453,"SHA-256 VERIFIED",mint,11.4f,.131f,.5f);
    for (int i=0; i<2; ++i) {
        string part=sb.receipt_sha256.substr(i*32,32);
        f.center(p.x,484+23*i,part,soft,fitText(part,10.2f,268));
    }
}

void render(FrameBuffer& f,const FrameBuffer& plate,const StoryboardData& sb,
            const SceneSpec& sc,int local,int global,int total) {
    float t=float(local)/sb.fps;
    float remaining=float(frames(sc,sb.fps)-1-local)/sb.fps;
    float enter=ease(t/.34f), leave=ease(remaining/.32f);
    f.rgba=plate.rgba;
    atmosphere(f,float(global)/sb.fps);
    FrameBuffer backdrop=(enter*leave<1 ? f : FrameBuffer(0,0));
    header(f,sb,sc,7*(leave-enter));
    callouts(f,sc,11*(1-enter*leave));
    if (sc.visual=="title_hero") hero(f,sb,sc,t,ease(t/.85f));
    else if (sc.visual=="qc_gauges") qc(f,sc,t);
    else if (sc.visual=="bipartite_graph") topology(f,sc,t);
    else if (sc.visual=="volcano_plot") volcano(f,sc,t);
    else if (sc.visual=="pipeline_corridor") mesh(f,sb,sc,t);
    else if (sc.visual=="verdict_scorecard") scorecard(f,sb,sc,t);
    else throw std::runtime_error("Unknown studio visual: "+sc.visual);
    if (!backdrop.rgba.empty()) {
        float opacity=.12f+.88f*enter*leave;
        for (size_t i=size_t(f.width)*4*60; i<f.rgba.size(); ++i)
            f.rgba[i]=byte(backdrop.rgba[i]+(f.rgba[i]-backdrop.rgba[i])*opacity);
    }
    footer(f,sb,sc,global,total);
}
} // namespace

int main(int argc,char** argv) try {
    const auto sb=loadStoryboardData();
    if (sb.scenes.empty() || sb.fps<=0) throw std::runtime_error("Invalid storyboard timeline");
    string mode=argc>=2 ? argv[1] : "--keyframes";
    if (mode=="--timeline") { timeline(sb); return 0; }
    bool raw=mode=="--raw-rgba";
    if (!raw && mode!="--keyframes")
        throw std::runtime_error("Expected --raw-rgba, --keyframes <dir> or --timeline");
    std::filesystem::path dir=argc>=3 ? argv[2] : "out/keyframes";
    if (raw) {
#ifdef _WIN32
        if (_setmode(_fileno(stdout), _O_BINARY)==-1)
            throw std::runtime_error("Cannot switch stdout to binary mode");
#endif
        std::ios::sync_with_stdio(false);
    } else std::filesystem::create_directories(dir);
    FrameBuffer f(sb.width,sb.height);
    const auto plate=studioPlate(sb.width,sb.height);
    int total=0,start=0;
    for (auto& sc : sb.scenes) total+=frames(sc,sb.fps);
    for (auto& sc : sb.scenes) {
        int n=frames(sc,sb.fps);
        if (raw) {
            for (int i=0; i<n; ++i) {
                render(f,plate,sb,sc,i,start+i,total);
                if (!std::cout.write(reinterpret_cast<const char*>(f.rgba.data()),f.rgba.size()))
                    throw std::runtime_error("Failed to write frame "+to_string(start+i));
            }
        } else {
            int key=n/2;
            if (!sc.focus_cues.empty()) {
                const auto& cue=sc.focus_cues.front();
                key=std::clamp(int(n*(cue.start_frac+cue.end_frac)*.5f),0,n-1);
            }
            render(f,plate,sb,sc,key,start+key,total);
            auto path=dir/("cpp_scene_"+padded(sc.index+1)+".ppm");
            if (!f.writePPM(path)) throw std::runtime_error("Failed to write "+path.string());
        }
        start+=n;
    }
    if (!raw) std::cout<<"CPP_KEYFRAMES_WRITTEN: "<<sb.scenes.size()<<" in "<<dir<<"\n";
    return std::cout.flush() ? 0 : 1;
} catch (const std::exception& e) {
    std::cerr<<"ERROR: "<<e.what()<<"\n";
    return 1;
}
