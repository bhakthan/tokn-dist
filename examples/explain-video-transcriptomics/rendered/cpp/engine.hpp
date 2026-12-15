#pragma once
// TOKN studio: signed-distance rasterization into straight, opaque RGBA.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <numbers>
#include <string>
#include <string_view>
#include <vector>

namespace tokn_explainer {

using std::string_view;
constexpr float pi = std::numbers::pi_v<float>, tau = 2 * pi;
inline float unit(float x) { return std::clamp(x, 0.f, 1.f); }
inline float ease(float x) { x = unit(x); return x*x*(3-2*x); }
inline float cycle(float x) { return x - std::floor(x); }
inline float sq(float x) { return x*x; }
inline uint8_t byte(float v) { return static_cast<uint8_t>(std::clamp(v + .5f, 0.f, 255.f)); }

struct Color {
    uint8_t r, g, b, a = 255;
    Color fade(float opacity) const { return {r,g,b,byte(a * unit(opacity))}; }
};
inline Color mix(Color a, Color b, float u) {
    return {byte(a.r+(b.r-a.r)*u), byte(a.g+(b.g-a.g)*u),
            byte(a.b+(b.b-a.b)*u), byte(a.a+(b.a-a.a)*u)};
}
constexpr Color white{241,248,255}, soft{178,202,223}, cyan{79,226,255},
                mint{78,240,187}, red{255,89,121}, amber{255,194,99},
                lilac{174,157,255}, navy{8,19,38};

struct Vec2 {
    float x, y;
    Vec2 operator+(Vec2 p) const { return {x+p.x,y+p.y}; }
    Vec2 operator-(Vec2 p) const { return {x-p.x,y-p.y}; }
    Vec2 operator*(float f) const { return {x*f,y*f}; }
    float dot(Vec2 v) const { return x*v.x+y*v.y; }
    float length() const { return std::sqrt(dot(*this)); }
};
inline Vec2 polar(float radius, float angle) {
    return {radius*std::cos(angle), radius*std::sin(angle)};
}
struct Vec3 {
    float x, y, z;
    Vec3 rotateX(float a) const {
        return {x, y*std::cos(a)-z*std::sin(a), z*std::cos(a)+y*std::sin(a)};
    }
    Vec3 rotateZ(float a) const {
        return {x*std::cos(a)-y*std::sin(a), y*std::cos(a)+x*std::sin(a), z};
    }
};
struct Camera {
    Vec2 origin;
    float focal;
    Vec2 project(Vec3 p) const {
        return origin + Vec2{p.x,p.y} * (focal/std::max(1.f,focal-p.z));
    }
};
struct Bezier {
    Vec2 a,b,c,d;
    Vec2 at(float t) const {
        float s = 1-t;
        return a*(s*s*s) + b*(3*s*s*t) + c*(3*s*t*t) + d*(t*t*t);
    }
};

// Original single-line alphabet. Hexadecimal xy pairs, ten-unit cap height,
// three-unit descenders. A space lifts the pen; q introduces a quadratic.
struct Glyph {
    float width;
    struct Segment { Vec2 a, b; };
    std::vector<Segment> strokes;
    Glyph(float w, string_view path) : width(w) {
        auto digit = [](char ch) { return float(ch <= '9' ? ch-'0' : ch-'A'+10); };
        auto point = [&]() {
            Vec2 p{digit(path[0]), digit(path[1])};
            path.remove_prefix(2);
            return p;
        };
        Vec2 p{};
        bool start = true;
        while (!path.empty()) {
            if (path.front() == ' ') { path.remove_prefix(1); start = true; }
            else if (start) { p = point(); start = false; }
            else if (path.front() == 'q') {
                path.remove_prefix(1);
                Vec2 a=p, b=point(), c=point();
                for (int i=1; i<=5; ++i) {
                    float t = i*.2f;
                    Vec2 v = a*sq(1-t) + b*(2*t*(1-t)) + c*sq(t);
                    strokes.push_back({p,v});
                    p = v;
                }
            } else {
                Vec2 v = point();
                strokes.push_back({p,v});
                p = v;
            }
        }
    }
};
inline const Glyph& glyph(unsigned char ch) {
    static const Glyph alphabet[] = {
        {2.8f,""}, {0,"0007 0A0A"}, {3,"0003 3033"}, {8,"301A 705A 0383 0787"},
        {6,"62q4131q0103q0435q6667q6939q1908 303A"},
        {10,"0AA0 20q0002q0424q4442q4020 86q6668q6A8AqAAA8qA686"},
        {8,"8569q4A3Aq0A08q0635q5252q5030q1012q13258A"},
        {0,"0003"}, {3,"30q0205q083A"}, {3,"00q3235q380A"},
        {6,"3036 0165 0561"}, {6,"0565 3238"}, {1,"191A0C"}, {5,"0555"},
        {0,"0A0A"}, {5,"0B50"},
        {6,"30q00040406q0A3Aq6A6664q6030"},
        {6,"02303A 1A5A"},
        {6,"02q0030q6063q64550A6A"},
        {6,"00602434q6467q6A3Aq1A09"},
        {6,"5A500767"}, {6,"60000434q6467q6A3Aq1A09"},
        {6,"50q00060607q0A3Aq6A67q6434q1406"},
        {6,"00601A"},
        {6,"30q0002q0535q6562q6030 35q0508q0A3Aq6A68q6535"},
        {6,"1Aq6A646463q6030q0003q0636q5664"},
        {0,"0303 0909"}, {1,"1313 191A0C"}, {6,"610569"}, {6,"0464 0767"},
        {6,"016509"}, {6,"02q0030q6062q64543637 3A3A"},
        {10,"7969qA9A5qA050q0005q0A5A 7477 74q4335q2637q484677"},
        {8,"0A408A 2666"},
        {7,"0A0040q7072q754505 45q7578q7A4A0A"},
        {7,"71q6040q000505q0A4Aq6A79"},
        {7,"0A0030q7075q7A3A0A"},
        {6,"60000A6A 0555"}, {6,"60000A 0555"},
        {7,"71q6040q0005q0A4Aq6A797545"},
        {7,"000A 707A 0575"}, {2,"0020 101A 0A2A"},
        {5,"5057q5A2Aq0A08"}, {7,"000A 7007 357A"},
        {6,"000A6A"}, {9,"0A0047909A"}, {7,"0A007A70"},
        {8,"40q0005q0A4Aq8A85q8040"},
        {7,"0A0040q7073q764606"},
        {8,"40q0005q0A4Aq8A85q8040 578B"},
        {7,"0A0040q7073q764606 467A"},
        {7,"71q6040q0002q043545q7578q7A3Aq1A09"},
        {8,"0080 404A"}, {7,"0006q0A3Aq7A7670"},
        {8,"004A80"}, {10,"002A55" "8AA0"}, {7,"007A 700A"},
        {8,"004680 464A"}, {7,"00700A7A"},
        {3,"30000B3B"}, {5,"005B"}, {3,"00303B0B"}, {6,"043064"},
        {6,"0C6C"}, {2,"0022"},
        {6,"04q0333q63666A 6636q0608q0A3Aq5A68"},
        {6,"000A 05q0333q6366q6A3Aq0A08"},
        {5,"54q4333q0306q0A3Aq4A59"},
        {6,"606A 65q6333q0306q0A3Aq6A68"},
        {6,"0666q6333q0306q0A3Aq5A69"},
        {4,"40q10131A 0343"},
        {6,"636Aq6D3Dq1D0C 65q6333q0306q0939q6967"},
        {6,"000A 06q0333q63666A"}, {0,"0000 030A"},
        {2,"2020 232Bq2D0D"}, {5,"000A 5308 265A"},
        {1,"0009q0A1A"},
        {10,"030A 05q0323q53555A 55q5373qA3A5AA"},
        {6,"030A 06q0333q63666A"},
        {6,"33q0306q0A3Aq6A66q6333"},
        {6,"030D 05q0333q6366q6A3Aq0A08"},
        {6,"636D 65q6333q0306q0A3Aq6A68"},
        {4,"030A 06q0343"},
        {5,"54q4333q0305q0626" "37q5758q5A2Aq1A09"},
        {4,"1018q1A4A 0343"}, {6,"0307q0A3Aq6A67 636A"},
        {6,"033A63"}, {9,"032A46" "7A93"}, {6,"036A 630A"},
        {6,"033A 632Cq1D0D"}, {5,"03530A5A"},
        {4,"40q1013q1505q1618q1B4B"}, {0,"000C"},
        {4,"00q3033q3545q3638q3B0B"}, {7,"06q032435q6574"}
    };
    static_assert(std::size(alphabet) == 95);
    return alphabet[(ch>=32 && ch<=126 ? ch : '?')-32];
}

inline float advance(char ch, float h, float tracking) {
    return (glyph(ch).width+2.65f)*h*.1f + tracking;
}
inline float measureText(string_view text, float h, float tracking=0) {
    float width = 0;
    for (char ch : text) width += advance(ch,h,tracking);
    return text.empty() ? 0 : width - 2.65f*h*.1f - tracking;
}
inline float fitText(string_view text, float size, float width) {
    return std::min(size, width/std::max(.01f,measureText(text,1)));
}
inline std::vector<string_view> wrapText(string_view text, float h, float maxWidth) {
    std::vector<string_view> lines;
    while (!text.empty()) {
        const auto first = text.find_first_not_of(' ');
        if (first == text.npos) break;
        text.remove_prefix(first);
        size_t end=0, space=0;
        float width = -.265f*h;
        while (end<text.size() && text[end]!='\n') {
            if (text[end]==' ') space=end;
            width += advance(text[end],h,0);
            if (width>maxWidth && end) {
                if (space) end=space;
                break;
            }
            ++end;
        }
        lines.push_back(text.substr(0,end));
        text.remove_prefix(end + (end<text.size() && text[end]=='\n'));
    }
    return lines;
}

struct FrameBuffer {
    int width, height;
    std::vector<uint8_t> rgba;
    FrameBuffer(int w, int h) : width(w), height(h), rgba(size_t(w)*h*4,255) {}

    void blendPixel(int x,int y,Color c,float coverage=1) {
        if (x<0 || x>=width || y<0 || y>=height || coverage<=0) return;
        auto* p = rgba.data() + (size_t(y)*width+x)*4;
        int a = byte(c.a*std::min(coverage,1.f));
        p[0]=(p[0]*(255-a)+c.r*a+127)/255;
        p[1]=(p[1]*(255-a)+c.g*a+127)/255;
        p[2]=(p[2]*(255-a)+c.b*a+127)/255;
    }
    template<class F> void raster(float x0,float y0,float x1,float y1,F fn) {
        const int right=std::min(width,int(x1)+2), bottom=std::min(height,int(y1)+2);
        for (int y=std::max(0,int(y0)-1); y<bottom; ++y)
            for (int x=std::max(0,int(x0)-1); x<right; ++x)
                fn(x,y,Vec2{x+.5f,y+.5f});
    }
    void addGlow(Vec2 c,float r,Color light) {
        if (r<=0 || !light.a) return;
        float gain=light.a/255.f, inv=1/sq(r);
        raster(c.x-r,c.y-r,c.x+r,c.y+r,[&](int x,int y,Vec2 p) {
            Vec2 v=p-c;
            float u=1-v.dot(v)*inv;
            if (u<=0) return;
            float a=gain*sq(sq(u));
            auto* dst=rgba.data()+(size_t(y)*width+x)*4;
            dst[0]=byte(dst[0]+light.r*a);
            dst[1]=byte(dst[1]+light.g*a);
            dst[2]=byte(dst[2]+light.b*a);
        });
    }
    void circle(Vec2 c,float r,Color col) {
        if (r<=0) return;
        raster(c.x-r,c.y-r,c.x+r,c.y+r,[&](int x,int y,Vec2 p) {
            blendPixel(x,y,col,r+.5f-(p-c).length());
        });
    }
    void sphere(Vec2 c,float r,Color col) {
        raster(c.x-r,c.y-r,c.x+r,c.y+r,[&](int x,int y,Vec2 p) {
            Vec2 v=(p-c)*(1/r);
            float d=v.dot(v), z=std::sqrt(unit(1-d));
            float diffuse=unit(.34f+.57f*z-.30f*v.x-.44f*v.y);
            float spec=unit(1-2*(sq(v.x+.28f)+sq(v.y+.38f)));
            Color tone=mix(navy,col,diffuse);
            blendPixel(x,y,mix(tone,white,sq(sq(spec))*.9f),r*(1-std::sqrt(d))+.5f);
        });
    }
    void ring(Vec2 c,float radius,Color col,float thickness=1) {
        float r=radius+thickness*.5f;
        raster(c.x-r,c.y-r,c.x+r,c.y+r,[&](int x,int y,Vec2 p) {
            blendPixel(x,y,col,thickness*.5f+.5f-std::abs((p-c).length()-radius));
        });
    }
    void line(Vec2 a,Vec2 b,Color col,float thickness=1) {
        Vec2 v=b-a;
        float r=thickness*.5f, inv=1/std::max(.00001f,v.dot(v));
        raster(std::min(a.x,b.x)-r,std::min(a.y,b.y)-r,
               std::max(a.x,b.x)+r,std::max(a.y,b.y)+r,[&](int x,int y,Vec2 p) {
            Vec2 w=p-a;
            blendPixel(x,y,col,r+.5f-(w-v*unit(w.dot(v)*inv)).length());
        });
    }
    void dashed(Vec2 a,Vec2 b,Color col,float thickness,float dash=6,float gap=5) {
        float len=(b-a).length();
        if (len<.01f) return;
        Vec2 dir=(b-a)*(1/len);
        for (float x=0; x<len; x+=dash+gap)
            line(a+dir*x,a+dir*std::min(x+dash,len),col,thickness);
    }
    void arc(Vec2 c,float radius,float angle,float sweep,Color col,float thickness=1) {
        int n=std::max(1,int(std::ceil(std::abs(sweep)*std::sqrt(radius*1.8f))));
        Vec2 last=c+polar(radius,angle);
        for (int i=1; i<=n; ++i) {
            Vec2 next=c+polar(radius,angle+sweep*i/n);
            line(last,next,col,thickness);
            last=next;
        }
    }
    void curve(const Bezier& path,Color start,Color end,float thickness) {
        int n=std::max(12,int(((path.b-path.a).length()+(path.c-path.b).length()+
                               (path.d-path.c).length())/8));
        float radius=thickness*.5f;
        // Union adjacent capsules before compositing translucent conduits.
        int left=int(std::min({path.a.x,path.b.x,path.c.x,path.d.x})-radius)-2;
        int top=int(std::min({path.a.y,path.b.y,path.c.y,path.d.y})-radius)-2;
        int w=int(std::max({path.a.x,path.b.x,path.c.x,path.d.x})+radius)-left+3;
        int h=int(std::max({path.a.y,path.b.y,path.c.y,path.d.y})+radius)-top+3;
        struct Coverage { float alpha=0, u=0; };
        std::vector<Coverage> pixels(w*h);
        Vec2 prev=path.a;
        for (int i=1; i<=n; ++i) {
            float t=float(i)/n;
            Vec2 p=path.at(t);
            Vec2 v=p-prev;
            float inv=1/std::max(.00001f,v.dot(v));
            raster(std::min(p.x,prev.x)-radius,std::min(p.y,prev.y)-radius,
                   std::max(p.x,prev.x)+radius,std::max(p.y,prev.y)+radius,
                   [&](int x,int y,Vec2 sample) {
                Vec2 delta=sample-prev;
                float u=unit(delta.dot(v)*inv);
                float alpha=radius+.5f-(delta-v*u).length();
                auto& cell=pixels[(y-top)*w+x-left];
                if (alpha>cell.alpha) cell={alpha,(i-1+u)/n};
            });
            prev=p;
        }
        for (int y=0; y<h; ++y)
            for (int x=0; x<w; ++x) {
                auto pixel=pixels[y*w+x];
                if (pixel.alpha>0) blendPixel(left+x,top+y,mix(start,end,pixel.u),pixel.alpha);
            }
    }
    static float boxDistance(Vec2 p,float x,float y,float w,float h,float r) {
        float dx=std::abs(p.x-x-w*.5f)-w*.5f+r;
        float dy=std::abs(p.y-y-h*.5f)-h*.5f+r;
        return dx>0 && dy>0 ? std::sqrt(dx*dx+dy*dy)-r : std::max(dx,dy)-r;
    }
    void fillRoundRect(float x,float y,float w,float h,float r,Color col) {
        if (w<=0 || h<=0) return;
        r=std::min({w*.5f,h*.5f,r});
        raster(x,y,x+w,y+h,[&](int i,int j,Vec2 p) {
            blendPixel(i,j,col,.5f-boxDistance(p,x,y,w,h,r));
        });
    }
    void strokeRoundRect(float x,float y,float w,float h,float r,Color col,float t=1) {
        raster(x-t,y-t,x+w+t,y+h+t,[&](int i,int j,Vec2 p) {
            blendPixel(i,j,col,.5f+t*.5f-std::abs(boxDistance(p,x,y,w,h,r)));
        });
    }
    void glass(float x,float y,float w,float h,Color tint=cyan,float r=18) {
        raster(x-15,y-10,x+w+15,y+h+22,[&](int i,int j,Vec2 p) {
            float d=boxDistance(p,x,y,w,h,r);
            if (d>-.5f) {
                float shadow=boxDistance(p,x,y+6,w,h,r);
                blendPixel(i,j,{0,3,11,105},sq(unit(1-shadow/15)));
            }
            if (d>1) return;
            float edge=unit(1-(p.y-y)/h);
            float gleam=sq(edge)*(.4f+.6f*unit(1-(p.x-x)/w));
            Color fill=mix({8,18,36,218},{21,43,67,214},gleam);
            blendPixel(i,j,fill,.5f-d);
            if (d>-1)
                blendPixel(i,j,mix({68,103,139,153},tint,gleam*.47f),1-std::abs(d));
        });
    }
    void drawText(float x,float y,string_view text,Color col,float h,
                  float weight=.117f,float tracking=0,bool rotate=false) {
        const float scale=h*.1f, radius=std::max(1.12f,h*weight)*.5f;
        // Max coverage, not repeated blending: joins stay as thin as stems.
        std::vector<float> mask;
        for (char ch : text) {
            const auto& g=glyph(ch);
            if (!g.strokes.empty()) {
                int ox=int(x-radius-2), oy=int(y-radius-2-(rotate ? g.width*scale : 0));
                int w=int((rotate ? 13 : g.width)*scale + 2*radius+6);
                int rows=int((rotate ? g.width : 13)*scale + 2*radius+6);
                mask.assign(w*rows,0);
                auto transform=[&](Vec2 p) {
                    return Vec2{x-ox,y-oy}+(rotate ? Vec2{p.y,-p.x} : p)*scale;
                };
                for (auto s : g.strokes) {
                    Vec2 a=transform(s.a), b=transform(s.b), v=b-a;
                    float inv=1/std::max(.00001f,v.dot(v));
                    int right=std::min(w,int(std::max(a.x,b.x)+radius)+2);
                    int bottom=std::min(rows,int(std::max(a.y,b.y)+radius)+2);
                    for (int j=std::max(0,int(std::min(a.y,b.y)-radius)-1); j<bottom; ++j) {
                        for (int i=std::max(0,int(std::min(a.x,b.x)-radius)-1); i<right; ++i) {
                            Vec2 q=Vec2{i+.5f,j+.5f}-a;
                            float dist=(q-v*unit(v.dot(q)*inv)).length();
                            auto& cell=mask[j*w+i];
                            cell=std::max(cell,radius+.5f-dist);
                        }
                    }
                }
                for (int j=0; j<rows; ++j)
                    for (int i=0; i<w; ++i)
                        if (mask[j*w+i]>0) blendPixel(ox+i,oy+j,col,mask[j*w+i]);
            }
            float step=advance(ch,h,tracking);
            if (rotate) y-=step; else x+=step;
        }
    }
    void center(float cx,float y,string_view text,Color col,float h,float weight=.117f,float tracking=0) {
        drawText(cx-measureText(text,h,tracking)*.5f,y,text,col,h,weight,tracking);
    }
    void drawWrappedText(float x,float y,float width,string_view text,Color col,float h,float leading) {
        for (auto part : wrapText(text,h,width)) {
            drawText(x,y,part,col,h);
            y+=leading;
        }
    }
    bool writePPM(const std::filesystem::path& path) const {
        std::ofstream file(path,std::ios::binary);
        file<<"P6\n"<<width<<" "<<height<<"\n255\n";
        std::vector<char> row(size_t(width)*3);
        for (int y=0; y<height; ++y) {
            for (int x=0; x<width; ++x)
                std::copy_n(rgba.data()+4*(size_t(y)*width+x),3,row.data()+3*x);
            file.write(row.data(),row.size());
        }
        file.close();
        return file.good();
    }
};

inline uint32_t hash(uint32_t x) {
    x ^= x >> 16; x *= 0x7feb352dU; x ^= x >> 15; x *= 0x846ca68bU;
    return x ^ (x >> 16);
}
inline float noise(uint32_t seed) { return (hash(seed)>>8)*(1.f/16777216); }

inline FrameBuffer studioPlate(int w,int h) {
    FrameBuffer base(w,h);
    for (int y=0; y<h; ++y) {
        for (int x=0; x<w; ++x) {
            float u=float(x)/w,v=float(y)/h;
            float left=sq(unit(1-2*sq(u-.08f)-3*sq(v-.28f)));
            float right=sq(unit(1-3*sq(u-.91f)-3*sq(v-.44f)));
            float shade=1-.87f*(sq(u-.5f)+sq(v-.5f));
            float grain=(noise(y*w+x)-.5f)*2;
            auto* p=base.rgba.data()+4*(size_t(y)*w+x);
            p[0]=byte((6+v*6+16*right)*shade+grain);
            p[1]=byte((13+22*left+5*right)*shade+grain);
            p[2]=byte((29+27*left+27*right)*shade+grain);
        }
    }
    return base;
}
inline void atmosphere(FrameBuffer& fb,float t) {
    float horizon=fb.height*.32f, cx=fb.width*.5f+20*std::sin(t*.23f);
    for (int i=-19; i<=19; ++i)
        fb.line({cx+i*27,horizon},{cx+i*163,float(fb.height)},cyan.fade(.042f));
    for (int i=0; i<14; ++i) {
        float d=(i+cycle(.42f*t))/14;
        float y=horizon+sq(d)*(fb.height-horizon);
        fb.line({0,y},{float(fb.width),y},cyan.fade(.075f*d));
    }
    for (uint32_t i=0; i<180; ++i) {
        float depth=noise(3*i+1), phase=noise(3*i+2);
        Vec2 p{fb.width*noise(3*i+3)+10*std::sin(t*.24f+30*phase),
               fb.height*cycle(phase-t*(.003f+.009f*depth))};
        Color c=i%4 ? cyan : lilac;
        float k=(.16f+depth*.34f)*(.72f+.28f*std::sin(t+phase*81))*(.33f+.67f*ease((p.y-115)/72));
        fb.addGlow(p,7+depth*11,c.fade(k*.3f));
        fb.circle(p,.55f+sq(depth)*1.25f,c.fade(k));
    }
}

} // namespace tokn_explainer
