/* CertVault – MonolithAurora WebGL Background (Vanilla JS, no OGL) */
(function () {
  'use strict';

  /* ── Helpers ── */
  function hex2rgb(hex) {
    const r = parseInt(hex.slice(1, 3), 16) / 255;
    const g = parseInt(hex.slice(3, 5), 16) / 255;
    const b = parseInt(hex.slice(5, 7), 16) / 255;
    return [r, g, b];
  }
  function lerp(a, b, t) { return a + (b - a) * t; }

  /* ── Shaders (same as MonolithAurora) ── */
  const VERT = `
    attribute vec2 a_pos;
    attribute vec2 a_uv;
    varying vec2 vUv;
    void main(){vUv=a_uv;gl_Position=vec4(a_pos,0.0,1.0);}
  `;

  const FRAG = `
    precision highp float;
    uniform float uTime;
    uniform vec2  uRes;
    uniform vec2  uMouse;
    uniform vec3  uBase;
    uniform vec3  uWave;
    uniform float uSpeed;
    uniform float uIntensity;
    varying vec2 vUv;

    vec3 permute(vec3 x){return mod(((x*34.0)+1.0)*x,289.0);}
    float snoise(vec2 v){
      const vec4 C=vec4(.211324865405187,.366025403784439,-.577350269189626,.024390243902439);
      vec2 i=floor(v+dot(v,C.yy));
      vec2 x0=v-i+dot(i,C.xx);
      vec2 i1=(x0.x>x0.y)?vec2(1.,0.):vec2(0.,1.);
      vec4 x12=x0.xyxy+C.xxzz;
      x12.xy-=i1;
      i=mod(i,289.);
      vec3 p=permute(permute(i.y+vec3(0.,i1.y,1.))+i.x+vec3(0.,i1.x,1.));
      vec3 m=max(.5-vec3(dot(x0,x0),dot(x12.xy,x12.xy),dot(x12.zw,x12.zw)),0.);
      m=m*m;m=m*m;
      vec3 x=2.*fract(p*C.www)-1.;
      vec3 h=abs(x)-.5;
      vec3 a0=x-floor(x+.5);
      vec3 g;
      g.x=a0.x*x0.x+h.x*x0.y;
      g.yz=a0.yz*x12.xz+h.yz*x12.yw;
      return 130.*dot(m,g);
    }

    void main(){
      vec2 uv=vUv;
      float ratio=uRes.x/uRes.y;
      vec2 pos=vec2(uv.x*ratio,uv.y*0.4);
      float mDist=distance(uv,uMouse);
      pos.x+=(uv.x-uMouse.x)*smoothstep(.6,0.,mDist)*0.2;
      float t=uTime*uSpeed*0.2;
      float n1=snoise(pos+t);
      float n2=snoise(pos*1.5-t+n1);
      float n3=snoise(pos*2.+n2+t*.5);
      float curtain=smoothstep(-.2,.5,n3);
      curtain*=smoothstep(0.,.3,uv.y)*smoothstep(1.,.7,uv.y);
      vec3 color=mix(uBase,uWave,curtain*.4);
      float spec=pow(max(0.,n3),5.)*uIntensity;
      color+=spec*vec3(1.);
      float grain=fract(sin(dot(uv,vec2(12.9898,78.233)))*43758.5453)*.08;
      color+=grain*.1;
      gl_FragColor=vec4(color,1.);
    }
  `;

  function compile(gl, type, src) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src);
    gl.compileShader(s);
    return s;
  }

  function initAurora(opts) {
    opts = opts || {};
    const base = hex2rgb(opts.baseColor || '#080808');
    const wave = hex2rgb(opts.waveColor || '#888888');
    const spd  = opts.speed     || 0.5;
    const inty = opts.intensity || 1.0;

    const canvas = document.createElement('canvas');
    canvas.id = 'aurora-canvas';
    canvas.style.cssText =
      'position:fixed;top:0;left:0;width:100%;height:100%;z-index:0;pointer-events:none;display:block;';
    document.body.insertBefore(canvas, document.body.firstChild);

    const gl = canvas.getContext('webgl') || canvas.getContext('experimental-webgl');
    if (!gl) { canvas.remove(); return; }

    const prog = gl.createProgram();
    gl.attachShader(prog, compile(gl, gl.VERTEX_SHADER,   VERT));
    gl.attachShader(prog, compile(gl, gl.FRAGMENT_SHADER, FRAG));
    gl.linkProgram(prog);
    gl.useProgram(prog);

    /* Fullscreen triangle */
    const verts = new Float32Array([-1,-1, 3,-1, -1,3]);
    const uvs   = new Float32Array([ 0, 0, 2, 0,  0,2]);

    function mkBuf(data) {
      const b = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, b);
      gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      return b;
    }

    const posLoc = gl.getAttribLocation(prog, 'a_pos');
    gl.bindBuffer(gl.ARRAY_BUFFER, mkBuf(verts));
    gl.enableVertexAttribArray(posLoc);
    gl.vertexAttribPointer(posLoc, 2, gl.FLOAT, false, 0, 0);

    const uvLoc = gl.getAttribLocation(prog, 'a_uv');
    gl.bindBuffer(gl.ARRAY_BUFFER, mkBuf(uvs));
    gl.enableVertexAttribArray(uvLoc);
    gl.vertexAttribPointer(uvLoc, 2, gl.FLOAT, false, 0, 0);

    const uTime  = gl.getUniformLocation(prog, 'uTime');
    const uRes   = gl.getUniformLocation(prog, 'uRes');
    const uMouse = gl.getUniformLocation(prog, 'uMouse');
    const uBase  = gl.getUniformLocation(prog, 'uBase');
    const uWave  = gl.getUniformLocation(prog, 'uWave');
    const uSpd   = gl.getUniformLocation(prog, 'uSpeed');
    const uInty  = gl.getUniformLocation(prog, 'uIntensity');

    gl.uniform3fv(uBase, base);
    gl.uniform3fv(uWave, wave);
    gl.uniform1f(uSpd,  spd);
    gl.uniform1f(uInty, inty);

    const mouse  = [0.5, 0.5];
    const target = [0.5, 0.5];

    function resize() {
      canvas.width  = window.innerWidth;
      canvas.height = window.innerHeight;
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.uniform2f(uRes, canvas.width, canvas.height);
    }

    window.addEventListener('resize', resize);
    window.addEventListener('mousemove', function (e) {
      target[0] = e.clientX / window.innerWidth;
      target[1] = 1.0 - e.clientY / window.innerHeight;
    });
    resize();

    function loop(t) {
      mouse[0] = lerp(mouse[0], target[0], 0.05);
      mouse[1] = lerp(mouse[1], target[1], 0.05);
      gl.uniform1f(uTime, t * 0.001);
      gl.uniform2fv(uMouse, mouse);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      requestAnimationFrame(loop);
    }
    requestAnimationFrame(loop);
  }

  window.initCertVaultAurora = initAurora;

  document.addEventListener('DOMContentLoaded', function () {
    initAurora({ baseColor: '#080808', waveColor: '#888888', speed: 0.5, intensity: 1.0 });
  });
})();
