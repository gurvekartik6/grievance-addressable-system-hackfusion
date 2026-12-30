import CommunityPublicProfile from '../../../community-public-profile';
export const metadata={title:'Civic contribution profile | JanSahayak AI'};
export default async function Page({params}:{params:Promise<{id:string}>}){
 const {id}=await params;
 return <CommunityPublicProfile id={id}/>;
}
