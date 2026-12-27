// Match framing.py and the floor operations in the deployed DINOv2 preprocessor.
export function framing(w,h,crop,focus) {
  let x=Math.floor(w*crop/100), y=Math.floor(h*crop/100);
  let width=w-2*x, height=h-2*y;
  if(focus){
    const edge=Math.min(width,height);
    const start=(size,position)=>Math.max(0,Math.min(size-edge,
      Math.floor((size*position+500)/1000)-Math.floor(edge/2)));
    x=start(w,focus[0]);
    y=start(h,focus[1]);
    width=height=edge;
  }
  const field=length=>{
    const scaled=Math.floor(length*256/Math.min(width,height));
    const start=Math.floor((scaled-224)/2);
    return [start*length/scaled,(start+224)*length/scaled];
  };
  const [l,r]=field(width), [t,b]=field(height);
  return {print:[x,y,x+width,y+height],model:[x+l,y+t,x+r,y+b]};
}
